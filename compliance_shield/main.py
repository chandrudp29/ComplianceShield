"""
FastAPI backend for the AI Compliance Shield.

Endpoints:
  GET  /health
  GET  /docs                          (auto-generated OpenAPI)
  POST /api/v1/sessions               create session
  DELETE /api/v1/sessions/{id}        end session
  POST /api/v1/preview-redaction      detect + redact, no LLM call
  POST /api/v1/process                full pipeline: redact → LLM → rehydrate → log
  GET  /api/v1/audit-logs             filtered audit records
  GET  /api/v1/stats                  aggregate compliance metrics
  GET  /api/v1/export/csv             download audit log as CSV
  DELETE /api/v1/users/{user_id}/data GDPR Article 17 erasure
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Header, Response
from fastapi.middleware.cors import CORSMiddleware

from . import audit_log, session_store
from .config import settings
from .llm_client import send_prompt
from .models import (
    ComplianceResponse,
    ComplianceReportResponse,
    LLMProvider,
    PIIEntity,
    PromptRequest,
    RedactedPreviewResponse,
    SessionCreateResponse,
    StatsResponse,
)
from .legal_hub import generate_compliance_report
from .pii_engine import compute_risk, detect, init_engines, redact, rehydrate

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Startup / shutdown                                                           #
# --------------------------------------------------------------------------- #


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting AI Compliance Shield...")
    audit_log.initialize_db()
    init_engines()  # loads spaCy model — slow on first call
    # Warmup: fire a dummy detection so the first real request is fast
    detect("Warmup call for John Smith john@example.com 555-1234")
    logger.info("Shield ready.")
    yield
    logger.info("Shield shutting down.")


app = FastAPI(
    title="AI Compliance Shield",
    description=(
        "PII-safe enterprise AI proxy. "
        "Redacts sensitive data before sending to LLMs and re-injects "
        "original values in the response. Full GDPR audit trail."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://ui:8501"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------- #
# Auth dependency                                                              #
# --------------------------------------------------------------------------- #


def require_api_key(x_api_key: Optional[str] = Header(default=None)) -> str:
    """Simple API-key auth. Upgrade to JWT in Month 2."""
    if x_api_key != settings.shield_api_key:
        raise HTTPException(
            status_code=401, detail="Invalid or missing X-API-Key header."
        )
    return x_api_key


# --------------------------------------------------------------------------- #
# Health                                                                       #
# --------------------------------------------------------------------------- #


@app.get("/health", tags=["meta"])
async def health():
    return {"status": "ok", "version": "0.1.0"}


# --------------------------------------------------------------------------- #
# Session management                                                           #
# --------------------------------------------------------------------------- #


@app.post("/api/v1/sessions", response_model=SessionCreateResponse, tags=["sessions"])
async def create_session(_: str = Depends(require_api_key)):
    """Create a new session for a multi-turn conversation."""
    sid = session_store.create_session()
    return SessionCreateResponse(
        session_id=sid,
        expires_in_seconds=settings.session_ttl_seconds,
    )


@app.delete("/api/v1/sessions/{session_id}", tags=["sessions"])
async def delete_session(session_id: str, _: str = Depends(require_api_key)):
    """Explicitly end a session and purge its in-memory PII mapping."""
    deleted = session_store.delete_session(session_id)
    return {"deleted": deleted, "session_id": session_id}


# --------------------------------------------------------------------------- #
# Preview redaction (no LLM call)                                              #
# --------------------------------------------------------------------------- #


@app.post(
    "/api/v1/preview-redaction",
    response_model=RedactedPreviewResponse,
    tags=["pipeline"],
)
async def preview_redaction(
    request: PromptRequest,
    background_tasks: BackgroundTasks,
    _: str = Depends(require_api_key),
):
    """
    Step 1 of 2. Show the user what will be redacted BEFORE sending to the LLM.
    Stores the mapping in the session store so /process can extend the TTL later.
    Does NOT call the LLM. Does NOT write to the audit log.
    """
    _validate_prompt_length(request.prompt)

    session = session_store.get_session(request.session_id)
    start_counters = session[1] if session else {}

    redacted_text, mapping, entities, counters = redact(
        request.prompt, start_counters=start_counters
    )

    # Store mapping in session for multi-turn continuity
    session_store.store_session(request.session_id, mapping, counters)

    background_tasks.add_task(session_store.purge_expired_sessions)

    return RedactedPreviewResponse(
        session_id=request.session_id,
        redacted_prompt=redacted_text,
        entities_found=entities,
        entity_count=len(entities),
        pii_detected=len(entities) > 0,
    )


# --------------------------------------------------------------------------- #
# Full pipeline                                                                 #
# --------------------------------------------------------------------------- #


@app.post(
    "/api/v1/process",
    response_model=ComplianceResponse,
    tags=["pipeline"],
)
async def process_prompt(
    request: PromptRequest,
    background_tasks: BackgroundTasks,
    _: str = Depends(require_api_key),
):
    """
    Full compliance pipeline:
      1. Validate input length
      2. Redact PII (always fresh — preview is visual only)
      3. Store mapping in session store
      4. Send REDACTED prompt to LLM
      5. Rehydrate LLM response with original values
      6. Log to audit DB (no PII values stored)
      7. Return response to caller

    The mapping dict lives only in this function's local scope.
    It is merged into session_store (RAM only) for multi-turn support
    and is garbage-collected from this scope when the function returns.
    """
    _validate_prompt_length(request.prompt)

    # Retrieve prior session counters for continuous numbering across turns
    prior_session = session_store.get_session(request.session_id)
    start_counters = prior_session[1] if prior_session else {}
    prior_mapping = prior_session[0] if prior_session else {}

    # Fresh redaction — always re-redact so edits between preview and send are handled
    redacted_text, new_mapping, entities, counters = redact(
        request.prompt, start_counters=start_counters
    )

    # Merge with prior session mapping for multi-turn rehydration
    merged_mapping = {**prior_mapping, **new_mapping}

    # Persist merged mapping in session store (RAM only, TTL reset)
    session_store.store_session(request.session_id, new_mapping, counters)

    # Call LLM with redacted prompt — no PII reaches the LLM provider
    raw_response, model_used, latency_ms = send_prompt(
        redacted_text,
        provider=request.provider,
    )

    # Rehydrate — restore original values in the LLM response
    rehydrated_response, missed = rehydrate(raw_response, merged_mapping)

    # Compute risk from entity types
    unique_types = list({e.entity_type for e in entities})
    risk_score, risk_level = compute_risk(unique_types, total_count=len(entities))

    # Write audit record — no original PII values stored
    log_id = audit_log.log_request(
        session_id=request.session_id,
        user_id=request.user_id,
        department=request.department,
        tenant_id=request.tenant_id,
        redacted_prompt=redacted_text,
        pii_entity_types=unique_types,
        pii_entity_count=len(entities),
        rehydration_misses=len(missed),
        llm_provider=request.provider.value,
        llm_model=model_used,
        response_length=len(rehydrated_response),
        latency_ms=latency_ms,
        risk_score=risk_score,
        risk_level=risk_level,
    )

    background_tasks.add_task(session_store.purge_expired_sessions)

    return ComplianceResponse(
        session_id=request.session_id,
        redacted_prompt=redacted_text,
        raw_llm_response=raw_response,
        rehydrated_response=rehydrated_response,
        entities_found=entities,
        rehydration_misses=missed,
        provider_used=request.provider.value,
        model_used=model_used,
        latency_ms=latency_ms,
        risk_score=risk_score,
        risk_level=risk_level,
        audit_log_id=log_id,
    )


# --------------------------------------------------------------------------- #
# Audit & compliance endpoints                                                 #
# --------------------------------------------------------------------------- #


@app.get("/api/v1/audit-logs", tags=["compliance"])
async def get_audit_logs(
    limit: int = 50,
    user_id: Optional[str] = None,
    risk_level: Optional[str] = None,
    tenant_id: str = settings.default_tenant_id,
    _: str = Depends(require_api_key),
):
    """Return recent audit records. Supports filtering by user_id and risk_level."""
    return audit_log.get_recent_logs(
        tenant_id=tenant_id,
        limit=min(limit, 500),
        user_id=user_id,
        risk_level=risk_level,
    )


@app.get("/api/v1/stats", response_model=StatsResponse, tags=["compliance"])
async def get_stats(
    tenant_id: str = settings.default_tenant_id,
    _: str = Depends(require_api_key),
):
    """Aggregate compliance metrics for the dashboard sidebar."""
    return audit_log.get_stats_summary(tenant_id=tenant_id)


@app.get("/api/v1/export/csv", tags=["compliance"])
async def export_csv(
    tenant_id: str = settings.default_tenant_id,
    user_id: Optional[str] = None,
    _: str = Depends(require_api_key),
):
    """
    Download audit log as CSV. GDPR Article 20 data portability.
    Safe to give to a regulator — contains no raw PII values.
    """
    csv_content = audit_log.export_logs_csv(tenant_id=tenant_id, user_id=user_id)
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=compliance_audit_log.csv"
        },
    )


@app.delete("/api/v1/users/{user_id}/data", tags=["compliance"])
async def erase_user_data(
    user_id: str,
    tenant_id: str = settings.default_tenant_id,
    _: str = Depends(require_api_key),
):
    """GDPR Article 17 — Right to Erasure. Soft-deletes all audit records for user_id."""
    count = audit_log.erase_user_data(user_id=user_id, tenant_id=tenant_id)
    return {
        "erased_records": count,
        "user_id": user_id,
        "gdpr_article": "17 — Right to Erasure",
    }


# --------------------------------------------------------------------------- #
# Legal Hub endpoint                                                           #
# --------------------------------------------------------------------------- #


@app.get(
    "/api/v1/compliance-report",
    response_model=ComplianceReportResponse,
    tags=["compliance"],
)
async def get_compliance_report(
    client_name: str = "Client",
    tenant_id: str = settings.default_tenant_id,
    days: int = 30,
    _: str = Depends(require_api_key),
):
    """
    Generate a client-ready compliance report (Anu's Legal Hub).
    Returns live audit stats + a fully rendered Markdown report.
    Safe to download and hand to a client's DPO or regulator.
    """
    from datetime import datetime, timezone

    stats = audit_log.get_stats_summary(tenant_id=tenant_id)
    report_md = generate_compliance_report(
        client_name=client_name,
        tenant_id=tenant_id,
        days=days,
    )
    return ComplianceReportResponse(
        client_name=client_name,
        tenant_id=tenant_id,
        days=days,
        generated_at=datetime.now(tz=timezone.utc).isoformat(),
        stats=stats,
        report_markdown=report_md,
    )


# --------------------------------------------------------------------------- #
# Helpers                                                                      #
# --------------------------------------------------------------------------- #


def _validate_prompt_length(prompt: str) -> None:
    if len(prompt) > settings.max_prompt_chars:
        raise HTTPException(
            status_code=413,
            detail=(
                f"Prompt too long ({len(prompt):,} chars). "
                f"Maximum allowed: {settings.max_prompt_chars:,} chars. "
                "For document analysis, use chunked processing (enterprise feature)."
            ),
        )

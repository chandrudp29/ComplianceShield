from __future__ import annotations

import uuid
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class LLMProvider(str, Enum):
    ANTHROPIC = "anthropic"
    OPENAI = "openai"


class PIIEntity(BaseModel):
    entity_type: str  # e.g. "PERSON", "CREDIT_CARD"
    placeholder: str  # e.g. "[PERSON_1]"
    start: int  # char offset in original text
    end: int
    score: float  # Presidio confidence 0.0–1.0


class PromptRequest(BaseModel):
    prompt: str
    user_id: str = "anonymous"
    department: str = "unknown"
    provider: LLMProvider = LLMProvider.ANTHROPIC
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    tenant_id: str = "default"


class RedactedPreviewResponse(BaseModel):
    session_id: str
    redacted_prompt: str
    entities_found: list[PIIEntity]
    entity_count: int
    pii_detected: bool


class ComplianceResponse(BaseModel):
    session_id: str
    redacted_prompt: str  # what was sent to the LLM (safe to show)
    raw_llm_response: str  # LLM response with placeholders still in it
    rehydrated_response: str  # final response with original values restored
    entities_found: list[PIIEntity]
    rehydration_misses: list[str]  # placeholders LLM did not preserve
    provider_used: str
    model_used: str
    latency_ms: int
    risk_score: float
    risk_level: str  # LOW | MEDIUM | HIGH | CRITICAL
    audit_log_id: int


class AuditLogEntry(BaseModel):
    id: int
    tenant_id: str
    session_id: str
    user_id: str
    department: str
    timestamp_utc: str
    pii_detected: bool
    pii_entity_types: list[str]
    pii_entity_count: int
    redacted_prompt: str
    rehydration_misses: int
    llm_provider: str
    llm_model: str
    response_length: int
    latency_ms: int
    risk_score: float
    risk_level: str


class StatsResponse(BaseModel):
    total_requests: int
    requests_with_pii: int
    pii_detection_rate: float
    avg_risk_score: float
    requests_last_24h: int
    risk_breakdown: dict[str, int]  # {"LOW": 12, "MEDIUM": 9, "HIGH": 7, "CRITICAL": 3}
    top_entity_types: list[dict[str, Any]]  # [{"type": "PERSON", "count": 18}, ...]


class SessionCreateResponse(BaseModel):
    session_id: str
    expires_in_seconds: int


class ComplianceReportResponse(BaseModel):
    client_name: str
    tenant_id: str
    days: int
    generated_at: str
    stats: dict[str, Any]
    report_markdown: str  # full Markdown report ready to download

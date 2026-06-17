"""
SQLite audit log — GDPR-compliant design.

What IS stored (safe):
  - redacted_prompt: contains only [PLACEHOLDER] tokens, no raw PII
  - pii_entity_types: JSON array of type names, e.g. ["PERSON", "EMAIL_ADDRESS"]
  - pii_entity_count, risk_score, risk_level
  - metadata: user_id, department, tenant_id, timestamps

What is NEVER stored:
  - Original PII values (names, account numbers, SSNs, etc.)
  - The placeholder→value mapping
  - The rehydrated LLM response (contains original values after restoration)

GDPR Article 30 fields included: gdpr_lawful_basis, retention_days, data_subject_country.
GDPR Article 17 (erasure): soft-delete via deleted_at column.
"""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Generator, Optional

from .config import settings

# --------------------------------------------------------------------------- #
# Schema                                                                       #
# --------------------------------------------------------------------------- #

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS audit_logs (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id            TEXT    NOT NULL DEFAULT 'default',
    session_id           TEXT    NOT NULL,
    user_id              TEXT    NOT NULL,
    department           TEXT    NOT NULL DEFAULT 'unknown',
    timestamp_utc        TEXT    NOT NULL,

    pii_detected         INTEGER NOT NULL DEFAULT 0,
    pii_entity_types     TEXT    NOT NULL DEFAULT '[]',
    pii_entity_count     INTEGER NOT NULL DEFAULT 0,
    redacted_prompt      TEXT    NOT NULL,
    rehydration_misses   INTEGER NOT NULL DEFAULT 0,

    llm_provider         TEXT    NOT NULL,
    llm_model            TEXT    NOT NULL,

    response_length      INTEGER NOT NULL DEFAULT 0,
    latency_ms           INTEGER NOT NULL DEFAULT 0,

    gdpr_lawful_basis    TEXT    NOT NULL DEFAULT 'legitimate_interest',
    retention_days       INTEGER NOT NULL DEFAULT 90,
    data_subject_country TEXT,

    risk_score           REAL    NOT NULL DEFAULT 0.0,
    risk_level           TEXT    NOT NULL DEFAULT 'LOW',

    deleted_at           TEXT    DEFAULT NULL
);

CREATE TABLE IF NOT EXISTS gdpr_requests (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id        TEXT NOT NULL,
    request_type     TEXT NOT NULL,
    data_subject_id  TEXT NOT NULL,
    requested_at     TEXT NOT NULL,
    completed_at     TEXT DEFAULT NULL,
    status           TEXT NOT NULL DEFAULT 'pending'
);

CREATE INDEX IF NOT EXISTS idx_audit_tenant
    ON audit_logs(tenant_id, timestamp_utc DESC);
CREATE INDEX IF NOT EXISTS idx_audit_user
    ON audit_logs(tenant_id, user_id);
CREATE INDEX IF NOT EXISTS idx_audit_risk
    ON audit_logs(tenant_id, risk_level);
CREATE INDEX IF NOT EXISTS idx_audit_session
    ON audit_logs(session_id);
"""


# --------------------------------------------------------------------------- #
# Helpers                                                                      #
# --------------------------------------------------------------------------- #


def _utcnow() -> str:
    return datetime.now(tz=timezone.utc).isoformat()


@contextmanager
def _get_conn(
    db_path: str = settings.db_path,
) -> Generator[sqlite3.Connection, None, None]:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# Public API                                                                   #
# --------------------------------------------------------------------------- #


def initialize_db(db_path: str = settings.db_path) -> None:
    """Create tables and indexes if they don't exist. Idempotent."""
    with _get_conn(db_path) as conn:
        conn.executescript(_SCHEMA_SQL)


def log_request(
    *,
    session_id: str,
    user_id: str,
    department: str,
    tenant_id: str,
    redacted_prompt: str,
    pii_entity_types: list[str],
    pii_entity_count: int,
    rehydration_misses: int,
    llm_provider: str,
    llm_model: str,
    response_length: int,
    latency_ms: int,
    risk_score: float,
    risk_level: str,
    data_subject_country: Optional[str] = None,
    db_path: str = settings.db_path,
) -> int:
    """
    Insert one audit record. Returns the new row id.
    Keyword-only arguments prevent accidental positional mis-ordering.
    """
    pii_detected = 1 if pii_entity_count > 0 else 0

    with _get_conn(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO audit_logs (
                tenant_id, session_id, user_id, department, timestamp_utc,
                pii_detected, pii_entity_types, pii_entity_count,
                redacted_prompt, rehydration_misses,
                llm_provider, llm_model,
                response_length, latency_ms,
                risk_score, risk_level,
                data_subject_country
            ) VALUES (
                ?, ?, ?, ?, ?,
                ?, ?, ?,
                ?, ?,
                ?, ?,
                ?, ?,
                ?, ?,
                ?
            )
            """,
            (
                tenant_id,
                session_id,
                user_id,
                department,
                _utcnow(),
                pii_detected,
                json.dumps(sorted(set(pii_entity_types))),
                pii_entity_count,
                redacted_prompt,
                rehydration_misses,
                llm_provider,
                llm_model,
                response_length,
                latency_ms,
                round(risk_score, 4),
                risk_level,
                data_subject_country,
            ),
        )
    return cursor.lastrowid  # type: ignore[return-value]


def get_recent_logs(
    tenant_id: str = settings.default_tenant_id,
    limit: int = 50,
    user_id: Optional[str] = None,
    risk_level: Optional[str] = None,
    db_path: str = settings.db_path,
) -> list[dict[str, Any]]:
    """
    Fetch recent non-deleted audit records.
    Supports optional filtering by user_id and risk_level.
    """
    query = """
        SELECT * FROM audit_logs
        WHERE tenant_id = ? AND deleted_at IS NULL
    """
    params: list[Any] = [tenant_id]

    if user_id:
        query += " AND user_id = ?"
        params.append(user_id)
    if risk_level:
        query += " AND risk_level = ?"
        params.append(risk_level.upper())

    query += " ORDER BY timestamp_utc DESC LIMIT ?"
    params.append(limit)

    with _get_conn(db_path) as conn:
        rows = conn.execute(query, params).fetchall()

    results = []
    for row in rows:
        d = dict(row)
        d["pii_entity_types"] = json.loads(d["pii_entity_types"])
        d["pii_detected"] = bool(d["pii_detected"])
        results.append(d)
    return results


def get_stats_summary(
    tenant_id: str = settings.default_tenant_id,
    db_path: str = settings.db_path,
) -> dict[str, Any]:
    """Aggregate statistics for the Streamlit sidebar and /api/v1/stats endpoint."""
    cutoff_24h = (datetime.now(tz=timezone.utc) - timedelta(hours=24)).isoformat()

    with _get_conn(db_path) as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM audit_logs WHERE tenant_id=? AND deleted_at IS NULL",
            (tenant_id,),
        ).fetchone()[0]

        with_pii = conn.execute(
            "SELECT COUNT(*) FROM audit_logs WHERE tenant_id=? AND pii_detected=1 AND deleted_at IS NULL",
            (tenant_id,),
        ).fetchone()[0]

        avg_risk = (
            conn.execute(
                "SELECT AVG(risk_score) FROM audit_logs WHERE tenant_id=? AND deleted_at IS NULL",
                (tenant_id,),
            ).fetchone()[0]
            or 0.0
        )

        last_24h = conn.execute(
            "SELECT COUNT(*) FROM audit_logs WHERE tenant_id=? AND timestamp_utc >= ? AND deleted_at IS NULL",
            (tenant_id, cutoff_24h),
        ).fetchone()[0]

        risk_rows = conn.execute(
            """SELECT risk_level, COUNT(*) as cnt FROM audit_logs
               WHERE tenant_id=? AND deleted_at IS NULL GROUP BY risk_level""",
            (tenant_id,),
        ).fetchall()

        # Aggregate entity type counts from JSON arrays
        type_rows = conn.execute(
            "SELECT pii_entity_types FROM audit_logs WHERE tenant_id=? AND pii_detected=1 AND deleted_at IS NULL",
            (tenant_id,),
        ).fetchall()

    risk_breakdown = {r["risk_level"]: r["cnt"] for r in risk_rows}

    type_counts: dict[str, int] = {}
    for row in type_rows:
        for t in json.loads(row["pii_entity_types"]):
            type_counts[t] = type_counts.get(t, 0) + 1

    top_entity_types = sorted(
        [{"type": k, "count": v} for k, v in type_counts.items()],
        key=lambda x: x["count"],
        reverse=True,
    )[:10]

    return {
        "total_requests": total,
        "requests_with_pii": with_pii,
        "pii_detection_rate": round(with_pii / total, 4) if total else 0.0,
        "avg_risk_score": round(avg_risk, 4),
        "requests_last_24h": last_24h,
        "risk_breakdown": risk_breakdown,
        "top_entity_types": top_entity_types,
    }


def export_logs_csv(
    tenant_id: str = settings.default_tenant_id,
    user_id: Optional[str] = None,
    db_path: str = settings.db_path,
) -> str:
    """Return audit log as a CSV string. For GDPR Article 20 data portability."""
    import csv
    import io

    rows = get_recent_logs(
        tenant_id=tenant_id, user_id=user_id, limit=10000, db_path=db_path
    )
    if not rows:
        return "No records found.\n"

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=rows[0].keys())
    writer.writeheader()
    for row in rows:
        row["pii_entity_types"] = ", ".join(row["pii_entity_types"])
        writer.writerow(row)
    return output.getvalue()


def erase_user_data(
    user_id: str,
    tenant_id: str = settings.default_tenant_id,
    db_path: str = settings.db_path,
) -> int:
    """
    GDPR Article 17 — Right to Erasure. Soft-delete all records for user_id.
    Returns count of records marked as deleted.
    """
    with _get_conn(db_path) as conn:
        cursor = conn.execute(
            """UPDATE audit_logs SET deleted_at = ?
               WHERE user_id = ? AND tenant_id = ? AND deleted_at IS NULL""",
            (_utcnow(), user_id, tenant_id),
        )
        conn.execute(
            """INSERT INTO gdpr_requests (tenant_id, request_type, data_subject_id, requested_at, completed_at, status)
               VALUES (?, 'erasure', ?, ?, ?, 'complete')""",
            (tenant_id, user_id, _utcnow(), _utcnow()),
        )
    return cursor.rowcount


def purge_expired_records(db_path: str = settings.db_path) -> int:
    """
    Hard-delete records older than their retention_days. Run periodically.
    Returns count of permanently deleted records.
    """
    with _get_conn(db_path) as conn:
        cursor = conn.execute(
            """DELETE FROM audit_logs
               WHERE julianday('now') - julianday(timestamp_utc) > retention_days""",
        )
    return cursor.rowcount

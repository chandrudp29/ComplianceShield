"""
In-memory session store for multi-turn conversation PII mapping.

Design guarantees:
- All data lives ONLY in RAM. Nothing is written to disk.
- Server restart clears all sessions automatically.
- Each session expires after SESSION_TTL_SECONDS of inactivity.
- No threading.Lock needed: FastAPI's async event loop is single-threaded
  per worker, so concurrent dict access is safe without a lock.
- If you scale to multiple workers (--workers N), each worker has its own
  session store. For that case, switch to Redis. Not needed for MVP.

Session structure stored per session_id:
{
    "mapping":     {"[PERSON_1]": "John Doe", ...},
    "counters":    {"PERSON": 1, "EMAIL_ADDRESS": 2, ...},
    "expires_at":  datetime (UTC)
}
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from .config import settings

_store: dict[str, dict] = {}


def create_session() -> str:
    """Generate a fresh session_id. Does NOT store anything yet."""
    return str(uuid.uuid4())


def store_session(
    session_id: str,
    mapping: dict[str, str],
    counters: dict[str, int],
) -> None:
    """
    Save or MERGE session data into the store.

    - mapping: new entries are merged on top of any existing mapping for this session.
      New placeholders overwrite old ones with the same key (shouldn't happen in practice).
    - counters: take the max of existing vs incoming per entity type, so numbering
      is always monotonically increasing across turns.
    - TTL is reset to SESSION_TTL_SECONDS from now on every write.
    """
    existing = _store.get(session_id, {})
    merged_mapping = {**existing.get("mapping", {}), **mapping}
    existing_counters = existing.get("counters", {})
    merged_counters = {
        k: max(existing_counters.get(k, 0), counters.get(k, 0))
        for k in set(existing_counters) | set(counters)
    }

    _store[session_id] = {
        "mapping": merged_mapping,
        "counters": merged_counters,
        "expires_at": _now() + timedelta(seconds=settings.session_ttl_seconds),
    }


def get_session(
    session_id: str,
) -> Optional[tuple[dict[str, str], dict[str, int]]]:
    """
    Return (mapping, counters) if the session exists and hasn't expired.
    Returns None if not found or expired.
    Accessing a session resets its TTL (keep active conversations alive).
    """
    entry = _store.get(session_id)
    if entry is None:
        return None
    if entry["expires_at"] < _now():
        del _store[session_id]
        return None
    # Reset TTL on access
    entry["expires_at"] = _now() + timedelta(seconds=settings.session_ttl_seconds)
    return entry["mapping"], entry["counters"]


def delete_session(session_id: str) -> bool:
    """Explicitly delete a session (called from DELETE /api/v1/sessions/{id})."""
    existed = session_id in _store
    _store.pop(session_id, None)
    return existed


def purge_expired_sessions() -> int:
    """
    Remove all expired sessions from the store.
    Called as a FastAPI BackgroundTask after each request.
    Returns count of sessions purged.
    """
    now = _now()
    expired = [sid for sid, entry in _store.items() if entry["expires_at"] < now]
    for sid in expired:
        del _store[sid]
    return len(expired)


def active_session_count() -> int:
    """For monitoring — returns count of currently live sessions."""
    return len(_store)


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)

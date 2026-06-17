"""
Tests for the in-memory session store.
Run with: pytest tests/test_session_store.py -v
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import time
from unittest.mock import patch
from datetime import datetime, timedelta, timezone

from compliance_shield import session_store
from compliance_shield.session_store import (
    create_session,
    delete_session,
    get_session,
    purge_expired_sessions,
    store_session,
)


def setup_function():
    """Clear the store before each test."""
    session_store._store.clear()


def test_create_session_returns_uuid():
    sid = create_session()
    assert len(sid) == 36  # UUID4 format


def test_store_and_retrieve_session():
    sid = create_session()
    mapping = {"[PERSON_1]": "John"}
    counters = {"PERSON": 1}
    store_session(sid, mapping, counters)

    result = get_session(sid)
    assert result is not None
    m, c = result
    assert m["[PERSON_1]"] == "John"
    assert c["PERSON"] == 1


def test_merge_mapping_across_turns():
    """Turn 2 should merge with turn 1 mapping, not replace it."""
    sid = create_session()
    store_session(sid, {"[PERSON_1]": "Alice"}, {"PERSON": 1})
    store_session(
        sid, {"[EMAIL_ADDRESS_1]": "alice@corp.com"}, {"PERSON": 1, "EMAIL_ADDRESS": 1}
    )

    m, c = get_session(sid)
    assert "[PERSON_1]" in m
    assert "[EMAIL_ADDRESS_1]" in m


def test_counters_take_max():
    """Counters should always be the maximum seen, never decrease."""
    sid = create_session()
    store_session(sid, {}, {"PERSON": 2})
    store_session(sid, {}, {"PERSON": 1})  # lower value — should be ignored

    _, c = get_session(sid)
    assert c["PERSON"] == 2


def test_delete_session():
    sid = create_session()
    store_session(sid, {"[PERSON_1]": "Test"}, {"PERSON": 1})
    assert delete_session(sid) is True
    assert get_session(sid) is None


def test_delete_nonexistent_session_returns_false():
    assert delete_session("nonexistent-id") is False


def test_expired_session_returns_none():
    sid = create_session()
    store_session(sid, {"[PERSON_1]": "Alice"}, {"PERSON": 1})

    # Force expiry by backdating the expires_at
    session_store._store[sid]["expires_at"] = datetime.now(tz=timezone.utc) - timedelta(
        seconds=1
    )

    result = get_session(sid)
    assert result is None
    assert sid not in session_store._store  # should be auto-removed


def test_purge_expired_sessions():
    sid1 = create_session()
    sid2 = create_session()
    store_session(sid1, {}, {})
    store_session(sid2, {}, {})

    # Expire sid1 only
    session_store._store[sid1]["expires_at"] = datetime.now(
        tz=timezone.utc
    ) - timedelta(seconds=1)

    purged = purge_expired_sessions()
    assert purged == 1
    assert get_session(sid2) is not None

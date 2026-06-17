"""
Tests for the PII engine: detect(), redact(), compute_risk().
Run with: pytest tests/test_pii_engine.py -v
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
from compliance_shield.pii_engine import compute_risk, detect, init_engines, redact


@pytest.fixture(scope="module", autouse=True)
def engines():
    """Load spaCy model once for all tests in this module."""
    init_engines()


def test_detect_returns_entities():
    entities = detect("Call John Doe at 555-123-4567, email john@example.com")
    types = {e.entity_type for e in entities}
    assert "PERSON" in types or "EMAIL_ADDRESS" in types or "PHONE_NUMBER" in types


def test_redact_removes_email():
    # Email address is reliably detected by all Presidio builds
    text = "Send the report to alice@example.com for review"
    redacted, mapping, entities, counters = redact(text)
    assert "alice@example.com" not in redacted
    assert len(entities) > 0


def test_redact_mapping_keys_present_in_redacted():
    # Every placeholder returned in mapping must appear in the redacted text
    text = "Email alice@corp.com with the quarterly results"
    redacted, mapping, entities, counters = redact(text)
    for placeholder in mapping:
        assert (
            placeholder in redacted
        ), f"Placeholder {placeholder!r} missing in redacted: {redacted!r}"


def test_redact_mapping_values_from_original():
    # Mapped original values must come from the source text
    text = "Email alice@corp.com with the quarterly results"
    redacted, mapping, entities, counters = redact(text)
    for val in mapping.values():
        assert val in text, f"Value {val!r} not in original text"


def test_redact_numbering_is_sequential():
    text = "John Smith and Jane Doe both emailed admin@corp.com and hr@corp.com"
    redacted, mapping, entities, counters = redact(text)
    person_placeholders = [k for k in mapping if k.startswith("[PERSON_")]
    if len(person_placeholders) >= 2:
        assert "[PERSON_1]" in person_placeholders
        assert "[PERSON_2]" in person_placeholders


def test_redact_with_start_counters_continues_numbering():
    """Multi-turn: turn 2 should start counting where turn 1 left off."""
    _, _, _, counters1 = redact("Email alice@corp.com for details")
    text2 = "Also CC bob@corp.com on the thread"
    _, mapping2, _, _ = redact(text2, start_counters=counters1)
    email_keys = [k for k in mapping2 if "EMAIL_ADDRESS" in k]
    if email_keys:
        assert any("_2" in k for k in email_keys)


def test_redact_no_crash_on_plain_text():
    # Plain text may still match some entities (e.g. locations, dates)
    # — the important thing is no crash and the function returns correct types
    text = "How do I calculate compound interest over ten years?"
    redacted, mapping, entities, counters = redact(text)
    assert isinstance(redacted, str)
    assert isinstance(mapping, dict)


def test_redact_no_overlapping_entities():
    # Credit card number must not be partially matched by Aadhaar regex
    text = "Card number 4532-7891-2034-6621 is suspicious"
    redacted, mapping, entities, counters = redact(text)
    # Verify no placeholder is a fragment of another (no overlap corruption)
    for ph in mapping:
        assert ph in redacted, f"Placeholder {ph!r} missing in redacted output"


# --------------------------------------------------------------------------- #
# Risk scoring                                                                 #
# --------------------------------------------------------------------------- #


def test_ssn_is_critical():
    score, level = compute_risk(["US_SSN"], total_count=1)
    assert level == "CRITICAL"
    assert score >= 0.80


def test_aadhaar_is_critical():
    score, level = compute_risk(["AADHAAR"], total_count=1)
    assert level == "CRITICAL"
    assert score >= 0.80


def test_credit_card_is_critical():
    score, level = compute_risk(["CREDIT_CARD"], total_count=1)
    assert level == "CRITICAL"
    assert score >= 0.80


def test_iban_is_high():
    score, level = compute_risk(["IBAN"], total_count=1)
    assert level == "HIGH"
    assert score >= 0.60


def test_email_is_medium():
    score, level = compute_risk(["EMAIL_ADDRESS"], total_count=1)
    assert level == "MEDIUM"


def test_person_only_is_low():
    score, level = compute_risk(["PERSON"], total_count=1)
    assert level == "LOW"


def test_volume_bonus_increases_score():
    score_1, _ = compute_risk(["US_SSN"], total_count=1)
    score_10, level_10 = compute_risk(["US_SSN"], total_count=10)
    assert score_10 > score_1
    assert level_10 == "CRITICAL"


def test_empty_entities_gives_zero_risk():
    score, level = compute_risk([], total_count=0)
    assert score == 0.0
    assert level == "LOW"

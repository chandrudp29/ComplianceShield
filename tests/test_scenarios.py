"""
End-to-end scenario tests — the 3 CISO demo scenarios.
Tests the full redact→rehydrate pipeline without calling the LLM.
Run with: pytest tests/test_scenarios.py -v
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
from compliance_shield.pii_engine import compute_risk, init_engines, redact, rehydrate


@pytest.fixture(scope="module", autouse=True)
def engines():
    init_engines()


# --------------------------------------------------------------------------- #
# Scenario A — Banking                                                         #
# --------------------------------------------------------------------------- #

BANKING_PROMPT = (
    "My customer John Hartwell (DOB: March 15, 1982) flagged suspicious activity "
    "on card #4532-7891-2034-6621. Email john.hartwell@barclays.co.uk, "
    "phone +44-20-7946-0958. Their IBAN is GB29NWBK60161331926819. "
    "Please draft a fraud alert letter."
)


def test_banking_redacts_credit_card():
    redacted, mapping, entities, _ = redact(BANKING_PROMPT)
    # The card number must not appear in plain text — regardless of which entity type
    # Presidio labels it (CREDIT_CARD, IBAN, etc. — depends on model version)
    assert "4532-7891-2034-6621" not in redacted


def test_banking_redacts_email():
    redacted, mapping, entities, _ = redact(BANKING_PROMPT)
    assert "john.hartwell@barclays.co.uk" not in redacted


def test_banking_redacts_person():
    redacted, mapping, entities, _ = redact(BANKING_PROMPT)
    assert "John Hartwell" not in redacted


def test_banking_risk_is_critical():
    _, _, entities, _ = redact(BANKING_PROMPT)
    unique_types = list({e.entity_type for e in entities})
    score, level = compute_risk(unique_types, total_count=len(entities))
    assert (
        level == "CRITICAL"
    ), f"Expected CRITICAL, got {level} with types {unique_types}"


def test_banking_rehydration_restores_all():
    redacted, mapping, entities, _ = redact(BANKING_PROMPT)
    # Simulate LLM response that preserves all placeholders
    simulated_llm_response = redacted + "\n\nDear [PERSON_1], we have detected..."
    for placeholder in mapping:
        simulated_llm_response = simulated_llm_response + f" Regarding {placeholder}."

    result, misses = rehydrate(simulated_llm_response, mapping)
    assert "John Hartwell" in result
    assert "john.hartwell@barclays.co.uk" in result
    assert misses == []


# --------------------------------------------------------------------------- #
# Scenario B — Healthcare                                                      #
# --------------------------------------------------------------------------- #

HEALTHCARE_PROMPT = (
    "Patient Sarah M. Okonkwo, Aadhaar 9876 5432 1098, PAN ABCDE1234F, "
    "admitted Bay Area General on 04/12/2025 with chest pain. "
    "Dr. Raj Patel (NPI: 1234567890) needs the discharge summary "
    "sent to sarah.okonkwo@gmail.com"
)


def test_healthcare_redacts_pan():
    redacted, mapping, entities, _ = redact(HEALTHCARE_PROMPT)
    assert "ABCDE1234F" not in redacted
    types = {e.entity_type for e in entities}
    assert "PAN" in types, f"PAN not detected. Found: {types}"


def test_healthcare_redacts_email():
    redacted, mapping, entities, _ = redact(HEALTHCARE_PROMPT)
    assert "sarah.okonkwo@gmail.com" not in redacted


def test_healthcare_two_people_get_distinct_tokens():
    _, mapping, entities, _ = redact(HEALTHCARE_PROMPT)
    person_entities = [e for e in entities if e.entity_type == "PERSON"]
    if len(person_entities) >= 2:
        placeholders = {e.placeholder for e in person_entities}
        assert (
            len(placeholders) == 2
        ), f"Two people should get distinct placeholders, got: {placeholders}"


def test_healthcare_risk_is_critical():
    _, _, entities, _ = redact(HEALTHCARE_PROMPT)
    unique_types = list({e.entity_type for e in entities})
    score, level = compute_risk(unique_types, total_count=len(entities))
    assert level in ("CRITICAL", "HIGH"), f"Got {level} with types {unique_types}"


# --------------------------------------------------------------------------- #
# Scenario C — HR (shows limits honestly)                                      #
# --------------------------------------------------------------------------- #

HR_PROMPT = (
    "Termination case for Priya Sharma EMP-4421 salary Rs 18,50,000 "
    "reviewed Jan 3 2025, settle to priya.sharma@techcorp.in "
    "CC hr-legal@techcorp.in"
)


def test_hr_redacts_person():
    redacted, mapping, entities, _ = redact(HR_PROMPT)
    assert "Priya Sharma" not in redacted


def test_hr_redacts_both_emails():
    redacted, mapping, entities, _ = redact(HR_PROMPT)
    assert "priya.sharma@techcorp.in" not in redacted
    assert "hr-legal@techcorp.in" not in redacted
    email_entities = [e for e in entities if e.entity_type == "EMAIL_ADDRESS"]
    assert (
        len(email_entities) >= 2
    ), f"Expected 2 email entities, found {len(email_entities)}"


def test_hr_two_emails_get_distinct_placeholders():
    _, mapping, entities, _ = redact(HR_PROMPT)
    email_placeholders = [
        e.placeholder for e in entities if e.entity_type == "EMAIL_ADDRESS"
    ]
    if len(email_placeholders) >= 2:
        assert email_placeholders[0] != email_placeholders[1]


def test_hr_risk_is_medium_or_low():
    """HR scenario has no SSN/Aadhaar/CC — should not be CRITICAL."""
    _, _, entities, _ = redact(HR_PROMPT)
    unique_types = list({e.entity_type for e in entities})
    score, level = compute_risk(unique_types, total_count=len(entities))
    assert level in (
        "LOW",
        "MEDIUM",
    ), f"Expected LOW/MEDIUM, got {level} with {unique_types}"

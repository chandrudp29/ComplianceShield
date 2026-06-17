"""
Rehydration edge case tests.
These MUST all pass before demoing to any CISO.
Run with: pytest tests/test_rehydration_edge_cases.py -v
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from compliance_shield.pii_engine import rehydrate


def test_case_insensitive_placeholder():
    """LLM writes [person_1] instead of [PERSON_1] — must still rehydrate."""
    response = "Dear [person_1], your account has been reviewed."
    mapping = {"[PERSON_1]": "John Doe"}
    result, misses = rehydrate(response, mapping)
    assert result == "Dear John Doe, your account has been reviewed."
    assert misses == []


def test_same_placeholder_multiple_times():
    """[PERSON_1] appears twice in the response — both must be replaced."""
    response = "[PERSON_1] said that [PERSON_1] would call back tomorrow."
    mapping = {"[PERSON_1]": "Sarah"}
    result, misses = rehydrate(response, mapping)
    assert result == "Sarah said that Sarah would call back tomorrow."
    assert misses == []


def test_multiple_entity_types():
    """Multiple entity types in one response — all replaced correctly."""
    response = "Please send [EMAIL_ADDRESS_1] the invoice addressed to [PERSON_1]."
    mapping = {"[EMAIL_ADDRESS_1]": "john@company.com", "[PERSON_1]": "John Smith"}
    result, misses = rehydrate(response, mapping)
    assert result == "Please send john@company.com the invoice addressed to John Smith."
    assert misses == []


def test_graceful_failure_when_llm_drops_placeholder():
    """LLM paraphrased and lost [PERSON_1] — return response unchanged, log the miss."""
    response = "The account holder will receive a notification by email."
    mapping = {"[PERSON_1]": "John Doe"}
    result, misses = rehydrate(response, mapping)
    # Response should be unchanged — do NOT guess or fabricate
    assert result == response
    assert "[PERSON_1]" in misses


def test_two_people_numbered_correctly():
    """Two PERSON entities with distinct placeholders — both restored."""
    response = "[PERSON_1] is [PERSON_2]'s direct manager in the Finance department."
    mapping = {"[PERSON_1]": "Alice Johnson", "[PERSON_2]": "Bob Kumar"}
    result, misses = rehydrate(response, mapping)
    assert (
        result
        == "Alice Johnson is Bob Kumar's direct manager in the Finance department."
    )
    assert misses == []


def test_longer_key_replaced_before_shorter():
    """[PERSON_10] must not be partially matched by [PERSON_1] replacement."""
    response = "Please contact [PERSON_10] and [PERSON_1] separately."
    mapping = {
        "[PERSON_1]": "Alice",
        "[PERSON_10]": "Zara",
    }
    result, misses = rehydrate(response, mapping)
    assert result == "Please contact Zara and Alice separately."
    assert misses == []


def test_empty_mapping():
    """No PII detected — response returned unchanged with no misses."""
    response = "This is a perfectly safe message with no personal data."
    mapping = {}
    result, misses = rehydrate(response, mapping)
    assert result == response
    assert misses == []


def test_iban_and_credit_card_together():
    """Financial PII mix — both tokens restored correctly."""
    response = "Transfer from [IBAN_1] to the card ending in [CREDIT_CARD_1]."
    mapping = {
        "[IBAN_1]": "GB29NWBK60161331926819",
        "[CREDIT_CARD_1]": "4532-7891-2034-6621",
    }
    result, misses = rehydrate(response, mapping)
    assert "GB29NWBK60161331926819" in result
    assert "4532-7891-2034-6621" in result
    assert misses == []

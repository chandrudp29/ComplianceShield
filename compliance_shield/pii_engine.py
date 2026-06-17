"""
PII detection, redaction, and rehydration using Microsoft Presidio.

Key design guarantees:
- Presidio engines are singletons (spaCy model loads only once at startup).
- redact() returns a mapping dict that MUST stay in caller memory.
  The mapping is NEVER written to disk or returned in any API response.
- rehydrate() does exact match first, then case-insensitive fallback.
  It NEVER guesses — unmatched placeholders are left visible and logged.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

from presidio_analyzer import AnalyzerEngine, RecognizerRegistry
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

from .custom_recognizers import get_custom_recognizers
from .models import PIIEntity

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------- #
# Singleton engines — initialised once in FastAPI lifespan, reused everywhere  #
# --------------------------------------------------------------------------- #
_analyzer: Optional[AnalyzerEngine] = None
_anonymizer: Optional[AnonymizerEngine] = None


def init_engines() -> None:
    """
    Load spaCy model and register custom recognizers.
    Call this ONCE from FastAPI lifespan at server startup, not per-request.
    Calling it again is a no-op (idempotent).

    Model preference: en_core_web_lg (best accuracy) → en_core_web_sm (fallback for dev/CI).
    Use `python3 -m spacy download en_core_web_lg` before the CISO demo.
    """
    global _analyzer, _anonymizer
    if _analyzer is not None:
        return

    import spacy

    # Choose the best available spaCy model
    for model_name in ("en_core_web_lg", "en_core_web_md", "en_core_web_sm"):
        if spacy.util.is_package(model_name):
            chosen_model = model_name
            break
    else:
        raise RuntimeError(
            "No spaCy English model found. Run: python3 -m spacy download en_core_web_lg"
        )

    logger.info("Initialising Presidio engines with spaCy model: %s ...", chosen_model)

    nlp_config = {
        "nlp_engine_name": "spacy",
        "models": [{"lang_code": "en", "model_name": chosen_model}],
    }
    nlp_engine = NlpEngineProvider(nlp_configuration=nlp_config).create_engine()

    registry = RecognizerRegistry()
    registry.load_predefined_recognizers(nlp_engine=nlp_engine)

    for recognizer in get_custom_recognizers():
        registry.add_recognizer(recognizer)

    _analyzer = AnalyzerEngine(nlp_engine=nlp_engine, registry=registry)
    _anonymizer = AnonymizerEngine()
    logger.info("Presidio engines ready (model: %s).", chosen_model)


def _deduplicate_overlapping(results: list) -> list:
    """
    When two Presidio results overlap (e.g. Aadhaar regex partially matches
    a credit card number), keep the one with the higher confidence score.
    If scores are equal, keep the longer span (more specific match).
    Returns results sorted by start position.
    """
    # Sort by score descending so higher-confidence results are kept first
    sorted_results = sorted(
        results, key=lambda r: (r.score, r.end - r.start), reverse=True
    )
    kept: list = []
    for candidate in sorted_results:
        overlaps_existing = any(
            candidate.start < k.end and candidate.end > k.start for k in kept
        )
        if not overlaps_existing:
            kept.append(candidate)
    kept.sort(key=lambda r: r.start)
    return kept


def _get_engines() -> tuple[AnalyzerEngine, AnonymizerEngine]:
    """Return initialised engines. Raises if init_engines() was never called."""
    if _analyzer is None or _anonymizer is None:
        # Lazy init fallback (e.g. running tests without FastAPI lifespan)
        init_engines()
    return _analyzer, _anonymizer  # type: ignore[return-value]


# --------------------------------------------------------------------------- #
# Public API                                                                   #
# --------------------------------------------------------------------------- #


def detect(text: str, language: str = "en") -> list[PIIEntity]:
    """
    Run Presidio on text and return detected PII entities sorted by position.
    Does NOT modify text. Safe to call repeatedly without side effects.
    """
    analyzer, _ = _get_engines()
    results = analyzer.analyze(text=text, language=language)
    results.sort(key=lambda r: r.start)

    entities: list[PIIEntity] = []
    counters: dict[str, int] = {}
    for result in results:
        counters[result.entity_type] = counters.get(result.entity_type, 0) + 1
        placeholder = f"[{result.entity_type}_{counters[result.entity_type]}]"
        entities.append(
            PIIEntity(
                entity_type=result.entity_type,
                placeholder=placeholder,
                start=result.start,
                end=result.end,
                score=round(result.score, 4),
            )
        )
    return entities


def redact(
    text: str,
    start_counters: dict[str, int] | None = None,
    language: str = "en",
) -> tuple[str, dict[str, str], list[PIIEntity], dict[str, int]]:
    """
    Detect PII and replace with numbered placeholders.

    Args:
        text:           Raw prompt potentially containing PII.
        start_counters: Per-type counter starting values for multi-turn numbering.
                        Pass the counters from a previous session turn so placeholder
                        numbers are continuous: turn-1 creates [PERSON_1], turn-2
                        creates [PERSON_2] (not [PERSON_1] again).
        language:       ISO 639-1 language code.

    Returns:
        redacted_text:  Text with PII replaced by [ENTITY_TYPE_N] tokens.
        mapping:        dict mapping placeholder → original value.
                        *** NEVER write this to disk or return it in an API response. ***
        entities:       List of PIIEntity for audit logging (no original values).
        final_counters: Updated per-type counters (pass to next session turn).
    """
    analyzer, _ = _get_engines()
    results = analyzer.analyze(text=text, language=language)

    if not results:
        return text, {}, [], dict(start_counters or {})

    # Remove overlapping entities: keep the highest-confidence one per span.
    # Without this, a credit card number can be partially matched by the
    # Aadhaar regex (both are groups of 4-digit numbers), causing garbled output.
    results = _deduplicate_overlapping(results)

    # Sort by position descending so we can replace from right to left
    # without invalidating earlier character offsets.
    results.sort(key=lambda r: r.start, reverse=True)

    counters: dict[str, int] = dict(start_counters or {})
    mapping: dict[str, str] = {}
    entities: list[PIIEntity] = []
    redacted = text

    for result in results:
        counters[result.entity_type] = counters.get(result.entity_type, 0) + 1
        placeholder = f"[{result.entity_type}_{counters[result.entity_type]}]"
        original_value = text[result.start : result.end]

        # Don't double-map: if same original value was already mapped keep first
        if placeholder not in mapping:
            mapping[placeholder] = original_value

        entities.append(
            PIIEntity(
                entity_type=result.entity_type,
                placeholder=placeholder,
                start=result.start,
                end=result.end,
                score=round(result.score, 4),
            )
        )
        redacted = redacted[: result.start] + placeholder + redacted[result.end :]

    # Reverse entities to return them in reading order (left→right)
    entities.reverse()
    return redacted, mapping, entities, counters


def rehydrate(
    text: str,
    mapping: dict[str, str],
) -> tuple[str, list[str]]:
    """
    Replace placeholders in LLM response with original values.

    Algorithm:
    1. Exact match: replace longest keys first (prevents partial-match bugs
       where [PERSON_1] gets partially replaced when [PERSON_10] also exists).
    2. Case-insensitive fallback: normalise response and key to uppercase,
       re-attempt any placeholders that exact match missed.
    3. Collect unmatched placeholders into `missed` list — do NOT guess.
       Return response as-is for missed ones (visible placeholder = safe failure mode).

    Args:
        text:    LLM response text (may contain placeholders).
        mapping: dict[placeholder → original_value] from redact().

    Returns:
        rehydrated_text: Text with placeholders restored where possible.
        missed:          List of placeholder keys the LLM did not preserve.
    """
    if not mapping:
        return text, []

    result = text
    missed: list[str] = []

    # Sort by key length descending to handle [PERSON_10] before [PERSON_1]
    sorted_keys = sorted(mapping.keys(), key=len, reverse=True)

    # Pass 1: exact match
    unresolved: list[str] = []
    for key in sorted_keys:
        if key in result:
            result = result.replace(key, mapping[key])
        else:
            unresolved.append(key)

    if not unresolved:
        return result, []

    # Pass 2: case-insensitive fallback
    result_upper = result.upper()
    still_unresolved: list[str] = []
    for key in unresolved:
        key_upper = key.upper()
        if key_upper in result_upper:
            # Find actual position and replace preserving original surrounding text
            pattern = re.compile(re.escape(key), re.IGNORECASE)
            result = pattern.sub(mapping[key], result)
        else:
            still_unresolved.append(key)
            missed.append(key)

    if missed:
        logger.warning(
            "Rehydration: %d placeholder(s) not found in LLM response: %s",
            len(missed),
            missed,
        )

    return result, missed


# --------------------------------------------------------------------------- #
# Risk scoring                                                                 #
# --------------------------------------------------------------------------- #

_CRITICAL = {"US_SSN", "AADHAAR", "CREDIT_CARD"}
_HIGH = {"IBAN", "IBAN_CODE", "PAN", "MEDICAL_LICENSE", "US_BANK_NUMBER"}
_MEDIUM = {"EMAIL_ADDRESS", "PHONE_NUMBER", "IP_ADDRESS", "LOCATION", "SWIFT_CODE"}
_LOW = {"PERSON", "DATE_TIME", "NRP"}


def compute_risk(
    unique_entity_types: list[str],
    total_count: int,
) -> tuple[float, str]:
    """
    Compute a risk score and level from detected entity types.

    Risk level is determined by the HIGHEST-severity entity type present.
    A volume bonus (max +0.2) rewards prompts with many PII items.

    Returns: (risk_score 0.0–1.0, risk_level "LOW"|"MEDIUM"|"HIGH"|"CRITICAL")
    """
    types = set(unique_entity_types)
    count_bonus = min(0.2, total_count * 0.02)

    if types & _CRITICAL:
        return min(1.0, 0.80 + count_bonus), "CRITICAL"
    if types & _HIGH:
        return min(1.0, 0.60 + count_bonus), "HIGH"
    if types & _MEDIUM:
        return min(1.0, 0.35 + count_bonus), "MEDIUM"
    if types & _LOW:
        return min(1.0, 0.10 + count_bonus), "LOW"
    return 0.0, "LOW"

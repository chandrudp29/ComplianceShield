"""
Custom Presidio recognizers for PII types not covered by default Presidio.
Covers Indian ID documents (Aadhaar, PAN) and international banking (IBAN, SWIFT).
"""

from presidio_analyzer import Pattern, PatternRecognizer


def get_custom_recognizers() -> list[PatternRecognizer]:
    """Return all custom recognizers to register with the AnalyzerEngine."""
    return [
        _aadhaar_recognizer(),
        _pan_recognizer(),
        _iban_recognizer(),
        _swift_recognizer(),
    ]


def _aadhaar_recognizer() -> PatternRecognizer:
    """
    Indian Aadhaar: 12 digits, optionally grouped as 4-4-4 with spaces or hyphens.
    Examples: 9876 5432 1098  |  987654321098  |  9876-5432-1098

    Context-boosted: score 0.85 with context words, 0.5 without.
    0.5 is above Presidio's default threshold (0.35) so it will still fire,
    but only flag it as AADHAAR when context reinforces it.
    """
    patterns = [
        Pattern(
            name="aadhaar_spaced",
            # Negative lookahead: don't match if followed by another digit group
            # (prevents partial match of 16-digit credit card numbers)
            regex=r"\b\d{4}[\s\-]\d{4}[\s\-]\d{4}(?![\s\-]\d)",
            score=0.85,
        ),
        Pattern(
            name="aadhaar_plain",
            regex=r"\b\d{12}\b",
            score=0.5,  # 12-digit number alone — needs context to be sure
        ),
    ]
    return PatternRecognizer(
        supported_entity="AADHAAR",
        patterns=patterns,
        context=["aadhaar", "aadhar", "uid", "uidai", "unique identification"],
        name="AadhaarRecognizer",
        supported_language="en",
    )


def _pan_recognizer() -> PatternRecognizer:
    """
    Indian PAN card: 5 uppercase letters + 4 digits + 1 uppercase letter.
    Examples: ABCDE1234F  |  ZZZZZ9999Z

    High confidence (0.9) — the format is highly specific with low false-positive rate.
    No context required.
    """
    patterns = [
        Pattern(
            name="pan_card",
            regex=r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",
            score=0.9,
        ),
    ]
    return PatternRecognizer(
        supported_entity="PAN",
        patterns=patterns,
        context=["pan", "permanent account", "income tax", "pan card", "pan number"],
        name="PANRecognizer",
        supported_language="en",
    )


def _iban_recognizer() -> PatternRecognizer:
    """
    IBAN (International Bank Account Number): 15–34 chars.
    Starts with 2-letter country code + 2 check digits + BBAN.
    Examples: GB29NWBK60161331926819  |  DE89370400440532013000

    Note: Presidio has a built-in IBAN_CODE recognizer via spaCy.
    This custom one is a fallback/supplement using pure regex.
    Entity type set to IBAN to avoid collision with built-in IBAN_CODE.
    """
    patterns = [
        Pattern(
            name="iban_standard",
            regex=r"\b[A-Z]{2}\d{2}[A-Z0-9]{4}\d{7}([A-Z0-9]{0,16})\b",
            score=0.85,
        ),
    ]
    return PatternRecognizer(
        supported_entity="IBAN",
        patterns=patterns,
        context=["iban", "bank account", "international bank", "wire", "transfer"],
        name="IBANRecognizer",
        supported_language="en",
    )


def _swift_recognizer() -> PatternRecognizer:
    """
    SWIFT/BIC code: 8 or 11 uppercase alphanumeric chars.
    Format: AAAA BB CC [XXX]  (bank + country + location + optional branch)
    Examples: NWBKGB2L  |  DEUTDEDB  |  CHASUS33XXX

    ⚠️ HIGH FALSE POSITIVE RISK: any 8-letter uppercase word matches structurally.
    Mitigation:
    - base_score = 0.01 (below Presidio threshold of 0.35 → will NOT fire without context)
    - With context words present, score is elevated to 0.85 by Presidio's context enhancer
    - This means SWIFT is ONLY detected when the surrounding text mentions wire transfers etc.
    """
    patterns = [
        Pattern(
            name="swift_8",
            regex=r"\b[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}\b",
            score=0.01,  # effectively disabled without context words
        ),
        Pattern(
            name="swift_11",
            regex=r"\b[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}[A-Z0-9]{3}\b",
            score=0.01,
        ),
    ]
    return PatternRecognizer(
        supported_entity="SWIFT_CODE",
        patterns=patterns,
        context=[
            "swift",
            "bic",
            "bic code",
            "wire transfer",
            "correspondent bank",
            "routing",
            "sort code",
        ],
        name="SWIFTRecognizer",
        supported_language="en",
    )

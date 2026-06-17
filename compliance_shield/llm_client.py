"""
LLM client — routes redacted prompts to Anthropic Claude or OpenAI GPT-4o.

Design invariant: this module has NO knowledge of PII mappings.
It only ever receives already-redacted text containing [PLACEHOLDER] tokens.
Rehydration happens upstream in the API layer.
"""

from __future__ import annotations

import logging
import time
from typing import Optional

from .config import settings
from .models import LLMProvider

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------- #
# System prompt injected into every request                                    #
# --------------------------------------------------------------------------- #

COMPLIANCE_SYSTEM_PROMPT = """You are a helpful enterprise AI assistant operating inside \
a compliance-controlled environment.

The user's message may contain placeholder tokens such as [PERSON_1], [EMAIL_ADDRESS_1], \
[CREDIT_CARD_1], [US_SSN_1], [AADHAAR_1], [IBAN_1], etc. \
These tokens represent sensitive data that has been temporarily anonymised for security reasons.

MANDATORY RULES — follow these without exception:
1. Copy every placeholder token EXACTLY as written — character for character, including \
   the square brackets, underscore, and number.
2. Do NOT expand, guess, paraphrase, or omit any placeholder token.
3. When referring to the same entity multiple times, always use the exact same token \
   (write [PERSON_1] again — never substitute "this person" or "the individual").
4. Treat each placeholder as an opaque code, like a variable name in a program.
5. Never invent new placeholder tokens not present in the original message.

Your response will be post-processed by the compliance system, which relies on exact \
token preservation to restore original values for the user."""


# --------------------------------------------------------------------------- #
# Lazy-initialised clients                                                     #
# --------------------------------------------------------------------------- #

_anthropic_client = None
_openai_client = None


def _get_anthropic():
    global _anthropic_client
    if _anthropic_client is None:
        from anthropic import Anthropic

        if not settings.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is not set in .env")
        _anthropic_client = Anthropic(api_key=settings.anthropic_api_key)
    return _anthropic_client


def _get_openai():
    global _openai_client
    if _openai_client is None:
        from openai import OpenAI

        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is not set in .env")
        _openai_client = OpenAI(api_key=settings.openai_api_key)
    return _openai_client


# --------------------------------------------------------------------------- #
# Public API                                                                   #
# --------------------------------------------------------------------------- #


def send_prompt(
    redacted_prompt: str,
    provider: LLMProvider = LLMProvider.ANTHROPIC,
    max_tokens: int = 2048,
    system_prompt: Optional[str] = None,
) -> tuple[str, str, int]:
    """
    Send a REDACTED prompt to the selected LLM provider.

    The prompt MUST already have PII replaced with [PLACEHOLDER] tokens.
    This function is intentionally unaware of the original values.

    Args:
        redacted_prompt: Prompt with PII replaced by placeholders.
        provider:        Which LLM backend to use.
        max_tokens:      Maximum tokens in the response.
        system_prompt:   Override the compliance system prompt (rarely needed).

    Returns:
        response_text: The raw LLM response (may contain placeholders — caller rehydrates).
        model_used:    Exact model identifier used (for audit log).
        latency_ms:    Wall-clock time of the API call in milliseconds.
    """
    sys_prompt = system_prompt or COMPLIANCE_SYSTEM_PROMPT

    if provider == LLMProvider.ANTHROPIC:
        return _call_anthropic(redacted_prompt, sys_prompt, max_tokens)
    elif provider == LLMProvider.OPENAI:
        return _call_openai(redacted_prompt, sys_prompt, max_tokens)
    else:
        raise ValueError(f"Unknown provider: {provider}")


def _call_anthropic(
    prompt: str,
    system_prompt: str,
    max_tokens: int,
) -> tuple[str, str, int]:
    client = _get_anthropic()
    model = settings.anthropic_model

    logger.debug("Calling Anthropic model=%s prompt_len=%d", model, len(prompt))
    t0 = time.monotonic()

    message = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system_prompt,
        messages=[{"role": "user", "content": prompt}],
    )

    latency_ms = int((time.monotonic() - t0) * 1000)
    response_text = message.content[0].text
    logger.debug(
        "Anthropic response latency=%dms len=%d", latency_ms, len(response_text)
    )
    return response_text, model, latency_ms


def _call_openai(
    prompt: str,
    system_prompt: str,
    max_tokens: int,
) -> tuple[str, str, int]:
    client = _get_openai()
    model = settings.openai_model

    logger.debug("Calling OpenAI model=%s prompt_len=%d", model, len(prompt))
    t0 = time.monotonic()

    completion = client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
    )

    latency_ms = int((time.monotonic() - t0) * 1000)
    response_text = completion.choices[0].message.content or ""
    logger.debug("OpenAI response latency=%dms len=%d", latency_ms, len(response_text))
    return response_text, model, latency_ms

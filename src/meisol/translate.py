"""Cross-language confirmation read-back via Sarvam Mayura (`mayura:v1`).

Translates confirmation prompts into Indic languages (e.g. Tamil, Hindi) and
performs a deterministic check that key identifiers and numeric values survived
translation. Never acts as human authorization.

Limitation: Numeric/ID token equality is NOT full semantic verification — it
cannot guarantee action type, polarity, or spoken comprehension are preserved.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass

from sarvamai import SarvamAI

from meisol.config import SarvamConfig

DEFAULT_TRANSLATE_MODEL = "mayura:v1"


@dataclass(frozen=True)
class TranslationCheckResult:
    ok: bool
    model: str
    source_language_code: str
    target_language_code: str
    source_text: str
    translated_text: str
    preserved_tokens: tuple[str, ...]
    missing_tokens: tuple[str, ...]
    latency_ms: float
    semantic_verified: bool = False
    verification_note: str = (
        "Token preservation only — does not verify action, polarity, or spoken comprehension."
    )


def _critical_tokens(text: str) -> list[str]:
    """Extract alphanumeric IDs and numbers that must survive translation."""
    ids = re.findall(r"\b[A-Za-z]{1,4}\d{1,8}\b", text)
    nums = re.findall(r"\b\d+(?:,\d+)*(?:\.\d+)?\b", text)
    seen: list[str] = []
    for tok in ids + nums:
        norm = tok.upper().replace(",", "")
        if norm not in seen:
            seen.append(norm)
    return seen


def translate_confirmation(
    text: str,
    config: SarvamConfig,
    *,
    source_language_code: str = "en-IN",
    target_language_code: str = "ta-IN",
    model: str = DEFAULT_TRANSLATE_MODEL,
) -> TranslationCheckResult:
    """Translate a confirmation prompt with Mayura and check token preservation."""
    if not text or not text.strip():
        raise ValueError("Source text must not be empty.")

    client = SarvamAI(
        api_subscription_key=config.api_key,
        timeout=config.timeout_seconds,
    )
    start = time.perf_counter()
    response = client.text.translate(
        input=text.strip(),
        source_language_code=source_language_code,
        target_language_code=target_language_code,
        mode="modern-colloquial",
        model=model,
        numerals_format="international",
        request_options={"timeout_in_seconds": int(config.timeout_seconds)},
    )
    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

    translated = getattr(response, "translated_text", "") or ""
    normalized_target = translated.upper().replace(",", "")

    preserved: list[str] = []
    missing: list[str] = []
    for tok in _critical_tokens(text):
        if tok in normalized_target:
            preserved.append(tok)
        else:
            missing.append(tok)

    return TranslationCheckResult(
        ok=True,
        model=model,
        source_language_code=source_language_code,
        target_language_code=target_language_code,
        source_text=text.strip(),
        translated_text=translated,
        preserved_tokens=tuple(preserved),
        missing_tokens=tuple(missing),
        latency_ms=latency_ms,
    )

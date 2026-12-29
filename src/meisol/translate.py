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
import unicodedata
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
    normalized = unicodedata.normalize("NFKC", text).upper()
    normalized = re.sub(
        r"(?<![\w,.])\d{1,3}(?:,\d{3})+(?!\d|,\d)",
        lambda m: m.group().replace(",", ""), normalized,
    )
    return re.findall(r"[A-Z]+\d+[A-Z]*|[+\-−]?\d+(?:[.,]\d+)*", normalized)


def checked_readback(source: str, result: TranslationCheckResult, language: str) -> str | None:
    """Allow only a complete, known dispatch question. Free translations stay text-only."""
    if not result.ok or result.source_text != source or result.target_language_code != language:
        return None
    match = re.fullmatch(
        r"Dispatch ([1-9]\d*) pieces for order ([A-Z]{1,4}\d+)\? (\d+) pieces will remain\.", source
    )
    if not match or language != "ta-IN":
        return None
    qty, code, left = match.groups()
    expected = f"{qty} துண்டுகளை {code} ஆர்டருக்கு அனுப்பவா? {left} துண்டுகள் மீதம் இருக்கும்."
    return expected if result.translated_text.strip() == expected else None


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
    expected = _critical_tokens(text)
    actual = _critical_tokens(translated)
    remaining = actual.copy()
    preserved, missing = [], []
    for token in expected:
        if token in remaining:
            remaining.remove(token)
            preserved.append(token)
        else:
            missing.append(token)

    return TranslationCheckResult(
        ok=bool(translated.strip()) and actual == expected,
        model=model,
        source_language_code=source_language_code,
        target_language_code=target_language_code,
        source_text=text.strip(),
        translated_text=translated,
        preserved_tokens=tuple(preserved),
        missing_tokens=tuple(missing),
        latency_ms=latency_ms,
    )

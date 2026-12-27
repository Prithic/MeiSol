"""Advisory independent transcription cross-check via Sarvam Dictate.

Agreement between Saaras and Dictate is an *advisory signal only* — it NEVER
constitutes sufficient human authorization for consequential actions.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from pathlib import Path

from sarvamai import SarvamAI

from meisol.config import SarvamConfig


def _normalize_for_compare(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


@dataclass(frozen=True)
class DictateComparisonResult:
    ok: bool
    primary_transcript: str
    advisory_transcript: str
    normalized_agreement: bool
    latency_ms: float
    note: str = "Advisory comparison only; model agreement never authorizes execution."


def compare_with_dictate(
    audio_path: Path,
    primary_transcript: str,
    config: SarvamConfig,
    *,
    language_code: str | None = None,
) -> DictateComparisonResult:
    """Run Dictate transcription on the same audio and compare against Saaras."""
    if not audio_path.is_file():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    client = SarvamAI(
        api_subscription_key=config.api_key,
        timeout=config.timeout_seconds,
    )
    kwargs: dict[str, object] = {
        "request_options": {"timeout_in_seconds": int(config.timeout_seconds)},
    }
    if language_code:
        kwargs["language_code"] = language_code

    start = time.perf_counter()
    with audio_path.open("rb") as audio_file:
        response = client.dictate.transcribe(file=audio_file, **kwargs)
    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

    advisory_text = getattr(response, "transcript", None) or getattr(response, "text", None) or ""
    agrees = _normalize_for_compare(primary_transcript) == _normalize_for_compare(advisory_text)

    return DictateComparisonResult(
        ok=True,
        primary_transcript=primary_transcript,
        advisory_transcript=advisory_text,
        normalized_agreement=agrees,
        latency_ms=latency_ms,
    )

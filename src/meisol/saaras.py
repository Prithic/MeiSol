"""Thin authenticated wrapper for Sarvam Saaras speech-to-text."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from sarvamai import SarvamAI

from meisol.config import SarvamConfig


@dataclass(frozen=True)
class TranscriptionResult:
    """Normalized summary of a live Saaras speech-to-text API response."""

    ok: bool
    model: str
    mode: str
    transcript: str
    language_code: str | None
    language_probability: float | None
    request_id: str | None
    latency_ms: float


def transcribe_file(
    audio_path: Path,
    config: SarvamConfig,
) -> TranscriptionResult:
    """Send a local audio file to Sarvam Saaras and measure wall-clock latency."""
    if not audio_path.is_file():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    client = SarvamAI(
        api_subscription_key=config.api_key,
        timeout=config.timeout_seconds,
    )

    kwargs: dict[str, object] = {
        "model": config.stt_model,
        "mode": config.stt_mode,
        "request_options": {"timeout_in_seconds": int(config.timeout_seconds)},
    }
    if config.stt_language_code:
        kwargs["language_code"] = config.stt_language_code

    start = time.perf_counter()
    with audio_path.open("rb") as audio_file:
        response = client.speech_to_text.transcribe(file=audio_file, **kwargs)
    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

    return TranscriptionResult(
        ok=True,
        model=config.stt_model,
        mode=config.stt_mode,
        transcript=response.transcript,
        language_code=getattr(response, "language_code", None),
        language_probability=getattr(response, "language_probability", None),
        request_id=getattr(response, "request_id", None),
        latency_ms=latency_ms,
    )

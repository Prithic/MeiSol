"""Spoken confirmation synthesis for MeiSol using public Sarvam Bulbul TTS.

Important:
- Spoken confirmation read-back is strictly separated from human authorization.
  Synthesizing or playing audio NEVER authorizes an action.
- This module uses the public documented `bulbul:v3` model. It is distinct from
  Sarvam's latest TTS preview model (configured only via ignored `local.env`
  for `scripts/smoke_preview_tts.py`).
"""

from __future__ import annotations

import base64
import time
from dataclasses import dataclass
from pathlib import Path

from sarvamai import SarvamAI

from meisol.config import SarvamConfig

PUBLIC_TTS_MODEL = "bulbul:v3"
DEFAULT_TTS_SPEAKER = "priya"


def detect_audio_format(data: bytes) -> str:
    """Detect audio container format from magic bytes."""
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    if data[:3] == b"ID3" or (len(data) >= 2 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return "mp3"
    if data[:4] == b"fLaC":
        return "flac"
    if data[:4] == b"OggS":
        return "ogg"
    if len(data) >= 12 and data[4:8] == b"ftyp":
        return "mp4/m4a"
    return "unknown"


@dataclass(frozen=True)
class TtsSynthesisResult:
    ok: bool
    model: str
    speaker: str
    language_code: str
    latency_ms: float
    bytes_written: int
    detected_format: str
    output_path: Path


def synthesize_confirmation(
    text: str,
    config: SarvamConfig,
    *,
    output_path: Path,
    language_code: str = "en-IN",
    speaker: str = DEFAULT_TTS_SPEAKER,
    model: str = PUBLIC_TTS_MODEL,
) -> TtsSynthesisResult:
    """Synthesize a confirmation prompt to a local private audio file."""
    if not text or not text.strip():
        raise ValueError("Confirmation text must not be empty.")

    client = SarvamAI(
        api_subscription_key=config.api_key,
        timeout=config.timeout_seconds,
    )
    start = time.perf_counter()
    response = client.text_to_speech.convert(
        text=text.strip(),
        language_code=language_code,
        speaker=speaker,
        model=model,
        request_options={"timeout_in_seconds": int(config.timeout_seconds)},
    )
    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

    audios = getattr(response, "audios", None) or []
    if not audios:
        raise RuntimeError("TTS API returned no audio payload.")

    audio_bytes = base64.b64decode(audios[0])
    detected = detect_audio_format(audio_bytes)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(audio_bytes)

    return TtsSynthesisResult(
        ok=True,
        model=model,
        speaker=speaker,
        language_code=language_code,
        latency_ms=latency_ms,
        bytes_written=len(audio_bytes),
        detected_format=detected,
        output_path=output_path,
    )

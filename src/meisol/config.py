"""Safe local configuration loading for MeiSol.

Secrets are read strictly from environment variables or an ignored local `.env`
file and are never exposed in `__repr__` output or error messages.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_STT_MODEL = "saaras:v4"
DEFAULT_STT_MODE = "transcribe"
DEFAULT_LLM_MODEL = "sarvam-105b"
DEFAULT_TIMEOUT_SECONDS = 30.0
ALLOWED_STT_MODES = frozenset(
    {"transcribe", "translate", "verbatim", "translit", "codemix"}
)


def load_local_env(dotenv_path: Path | None = None) -> None:
    """Load an optional local env file (`.env` or `local.env`) without overriding existing env vars."""
    if dotenv_path is not None:
        if dotenv_path.is_file():
            load_dotenv(dotenv_path=dotenv_path, override=False)
        fallback = dotenv_path.parent / "local.env"
        if not os.environ.get("SARVAM_API_KEY", "").strip() and fallback.is_file():
            load_dotenv(dotenv_path=fallback, override=False)
        return
    for candidate in (Path.cwd() / ".env", Path.cwd() / "local.env"):
        if candidate.is_file():
            load_dotenv(dotenv_path=candidate, override=False)


def _parse_timeout(raw: str | None) -> float:
    if not raw or not raw.strip():
        return DEFAULT_TIMEOUT_SECONDS
    value = float(raw.strip())
    if value <= 0 or value > 300:
        raise ValueError("SARVAM_REQUEST_TIMEOUT_SECONDS must be between 0 and 300.")
    return value


@dataclass(frozen=True)
class SarvamConfig:
    """Validated runtime configuration for Sarvam API clients."""

    api_key: str = field(repr=False)
    stt_model: str = DEFAULT_STT_MODEL
    stt_mode: str = DEFAULT_STT_MODE
    stt_language_code: str | None = None
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    llm_model: str = DEFAULT_LLM_MODEL

    @classmethod
    def from_env(cls, *, dotenv_path: Path | None = None) -> SarvamConfig:
        load_local_env(dotenv_path)
        api_key = os.environ.get("SARVAM_API_KEY", "").strip()
        if not api_key or api_key == "your_sarvam_api_key_here":
            raise RuntimeError(
                "SARVAM_API_KEY is not configured. Set it in your environment or "
                "in a git-ignored `.env` file (see `.env.example`)."
            )
        stt_mode = (
            os.environ.get("SARVAM_STT_MODE", DEFAULT_STT_MODE).strip()
            or DEFAULT_STT_MODE
        )
        if stt_mode not in ALLOWED_STT_MODES:
            raise ValueError(
                f"Unsupported SARVAM_STT_MODE {stt_mode!r}. "
                f"Allowed values: {sorted(ALLOWED_STT_MODES)}."
            )
        lang_raw = os.environ.get("SARVAM_STT_LANGUAGE_CODE", "").strip()
        return cls(
            api_key=api_key,
            stt_model=os.environ.get("SARVAM_STT_MODEL", DEFAULT_STT_MODEL).strip()
            or DEFAULT_STT_MODEL,
            stt_mode=stt_mode,
            stt_language_code=lang_raw or None,
            timeout_seconds=_parse_timeout(
                os.environ.get("SARVAM_REQUEST_TIMEOUT_SECONDS")
            ),
            llm_model=os.environ.get("SARVAM_LLM_MODEL", DEFAULT_LLM_MODEL).strip()
            or DEFAULT_LLM_MODEL,
        )


@dataclass(frozen=True)
class PreviewTtsConfig:
    """Configuration for private preview TTS smoke testing.

    The model identifier and optional endpoint are read only from ignored local
    environment variables and are excluded from `repr()` to avoid accidental
    disclosure in logs.
    """

    api_key: str = field(repr=False)
    model: str = field(repr=False)
    endpoint: str | None = field(default=None, repr=False)
    speaker: str | None = None
    language_code: str = "en-IN"
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS

    @classmethod
    def from_env(cls, *, dotenv_path: Path | None = None) -> PreviewTtsConfig:
        load_local_env(dotenv_path)
        api_key = os.environ.get("SARVAM_API_KEY", "").strip()
        if not api_key or api_key == "your_sarvam_api_key_here":
            raise RuntimeError(
                "SARVAM_API_KEY is not configured. Set it locally before running "
                "the preview TTS smoke test."
            )
        model = os.environ.get("SARVAM_PREVIEW_TTS_MODEL", "").strip()
        if not model:
            raise RuntimeError(
                "SARVAM_PREVIEW_TTS_MODEL is not configured. Set it only in your "
                "ignored local `.env` file or shell environment."
            )
        endpoint = os.environ.get("SARVAM_PREVIEW_TTS_ENDPOINT", "").strip() or None
        speaker = os.environ.get("SARVAM_PREVIEW_TTS_SPEAKER", "").strip() or None
        language_code = (
            os.environ.get("SARVAM_PREVIEW_TTS_LANGUAGE_CODE", "en-IN").strip()
            or "en-IN"
        )
        return cls(
            api_key=api_key,
            model=model,
            endpoint=endpoint,
            speaker=speaker,
            language_code=language_code,
            timeout_seconds=_parse_timeout(
                os.environ.get("SARVAM_REQUEST_TIMEOUT_SECONDS")
            ),
        )

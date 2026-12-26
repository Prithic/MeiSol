#!/usr/bin/env python3
"""Private Beta Testers TTS smoke test.

Reads ALL private configuration (model identifier, optional endpoint, optional
speaker) strictly from ignored local environment variables. This script contains
no confidential model identifiers, private URLs, or preview documentation.

Generated audio is restricted to `reports/private/` (git-ignored) and its
actual container format is detected from magic bytes rather than trusting the
filename extension.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
PRIVATE_OUTPUT_DIR = (REPO_ROOT / "reports" / "private").resolve()
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from sarvamai import SarvamAI  # noqa: E402
from sarvamai.environment import SarvamAIEnvironment  # noqa: E402

from meisol.config import PreviewTtsConfig  # noqa: E402


def detect_audio_format(data: bytes) -> str:
    """Inspect audio container format from magic bytes."""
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


def _ensure_private_output_path(path: Path) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(PRIVATE_OUTPUT_DIR)
    except ValueError as exc:
        raise ValueError(
            f"Output path must stay inside git-ignored {PRIVATE_OUTPUT_DIR}."
        ) from exc
    return resolved


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a private preview TTS smoke test using local env config."
    )
    parser.add_argument(
        "--text",
        default="Please confirm before I cancel order B17.",
        help="Short test phrase to synthesize privately.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=PRIVATE_OUTPUT_DIR / "preview_tts_sample.bin",
        help="Output path inside git-ignored reports/private/.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        out_path = _ensure_private_output_path(args.out)
        config = PreviewTtsConfig.from_env(dotenv_path=REPO_ROOT / ".env")
    except (RuntimeError, ValueError) as exc:
        print(f"CONFIG_ERROR: {exc}", file=sys.stderr)
        return 2

    client_kwargs: dict[str, object] = {
        "api_subscription_key": config.api_key,
        "timeout": config.timeout_seconds,
    }
    endpoint_applied = False
    if config.endpoint:
        # Apply configured base endpoint explicitly instead of silently ignoring it.
        base_url = config.endpoint.rstrip("/")
        client_kwargs["environment"] = SarvamAIEnvironment(
            base=base_url,
            creative=f"{base_url}/dubbing",
            production=base_url.replace("https://", "wss://").replace("http://", "ws://"),
        )
        endpoint_applied = True

    client = SarvamAI(**client_kwargs)

    kwargs: dict[str, object] = {
        "text": args.text,
        "language_code": config.language_code,
        "model": config.model,
        "request_options": {"timeout_in_seconds": int(config.timeout_seconds)},
    }
    if config.speaker:
        kwargs["speaker"] = config.speaker

    start = time.perf_counter()
    try:
        response = client.text_to_speech.convert(**kwargs)
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        payload = {
            "ok": False,
            "source": "live_api",
            "integration": "preview_tts",
            "endpoint_override_applied": endpoint_applied,
            "latency_ms": latency_ms,
            "error_type": type(exc).__name__,
            "status_code": getattr(exc, "status_code", None),
            "error_message": "Preview TTS request failed (private details suppressed).",
        }
        print(json.dumps(payload, indent=2))
        return 1

    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
    audios = getattr(response, "audios", None) or []
    if not audios:
        print(
            json.dumps(
                {
                    "ok": False,
                    "source": "live_api",
                    "integration": "preview_tts",
                    "endpoint_override_applied": endpoint_applied,
                    "latency_ms": latency_ms,
                    "error_message": "API returned no audio payload.",
                },
                indent=2,
            )
        )
        return 1

    audio_bytes = base64.b64decode(audios[0])
    detected_format = detect_audio_format(audio_bytes)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(audio_bytes)

    warnings: list[str] = []
    if detected_format == "unknown":
        warnings.append("Audio container format could not be identified from magic bytes.")

    # Do not print confidential model identifiers or endpoint URLs.
    print(
        json.dumps(
            {
                "ok": True,
                "source": "live_api",
                "integration": "preview_tts",
                "endpoint_override_applied": endpoint_applied,
                "latency_ms": latency_ms,
                "bytes_written": len(audio_bytes),
                "detected_format": detected_format,
                "output_path": str(out_path),
                "warnings": warnings,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

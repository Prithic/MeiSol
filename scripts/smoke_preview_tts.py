#!/usr/bin/env python3
"""Private Beta Testers TTS smoke test.

Reads ALL private configuration (model identifier, optional endpoint, optional
speaker) strictly from ignored local environment variables. This script contains
no confidential model identifiers, private URLs, or preview documentation.

Generated audio is written only under `reports/private/` (git-ignored).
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
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from sarvamai import SarvamAI  # noqa: E402

from meisol.config import PreviewTtsConfig  # noqa: E402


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
        default=REPO_ROOT / "reports" / "private" / "preview_tts_sample.wav",
        help="Output path (should remain inside git-ignored reports/private/).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        config = PreviewTtsConfig.from_env(dotenv_path=REPO_ROOT / ".env")
    except (RuntimeError, ValueError) as exc:
        print(f"CONFIG_ERROR: {exc}", file=sys.stderr)
        return 2

    client = SarvamAI(
        api_subscription_key=config.api_key,
        timeout=config.timeout_seconds,
    )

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
                    "latency_ms": latency_ms,
                    "error_message": "API returned no audio payload.",
                },
                indent=2,
            )
        )
        return 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    audio_bytes = base64.b64decode(audios[0])
    args.out.write_bytes(audio_bytes)

    # Do not print confidential model identifiers in output.
    print(
        json.dumps(
            {
                "ok": True,
                "source": "live_api",
                "integration": "preview_tts",
                "latency_ms": latency_ms,
                "bytes_written": len(audio_bytes),
                "output_path": str(args.out),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

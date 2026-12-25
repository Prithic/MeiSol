#!/usr/bin/env python3
"""Authenticated smoke test for Sarvam Saaras speech-to-text.

Usage:
    python scripts/smoke_saaras.py --audio recordings/private/sample.wav \
        --expected-text "Don't cancel order B17."

The API key is read strictly from `SARVAM_API_KEY` (environment or ignored `.env`)
and is never printed or logged.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running directly from repository root without editable install.
REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from meisol.config import SarvamConfig  # noqa: E402
from meisol.contracts import detect_polarity  # noqa: E402
from meisol.saaras import transcribe_file  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run an authenticated Saaras speech-to-text smoke test."
    )
    parser.add_argument(
        "--audio",
        required=True,
        type=Path,
        help="Path to a short (<= 30s) consented local audio file.",
    )
    parser.add_argument(
        "--expected-text",
        default=None,
        help="Independently annotated expected utterance text for comparison.",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Override SARVAM_STT_MODEL (default: saaras:v4).",
    )
    parser.add_argument(
        "--mode",
        default=None,
        help="Override SARVAM_STT_MODE (transcribe|translate|verbatim|translit|codemix).",
    )
    parser.add_argument(
        "--language-code",
        default=None,
        help="Optional BCP-47 language code override (e.g. en-IN, ta-IN, hi-IN).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=None,
        help="Optional request timeout in seconds.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        config = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
    except (RuntimeError, ValueError) as exc:
        print(f"CONFIG_ERROR: {exc}", file=sys.stderr)
        return 2

    if args.model or args.mode or args.language_code is not None or args.timeout is not None:
        config = SarvamConfig(
            api_key=config.api_key,
            stt_model=args.model or config.stt_model,
            stt_mode=args.mode or config.stt_mode,
            stt_language_code=(
                args.language_code
                if args.language_code is not None
                else config.stt_language_code
            ),
            timeout_seconds=args.timeout if args.timeout is not None else config.timeout_seconds,
            llm_model=config.llm_model,
        )

    try:
        result = transcribe_file(args.audio, config)
    except FileNotFoundError as exc:
        print(f"AUDIO_ERROR: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        # Avoid dumping raw headers or keys; surface status/message safely.
        status_code = getattr(exc, "status_code", None)
        payload = {
            "ok": False,
            "source": "live_api",
            "model": config.stt_model,
            "mode": config.stt_mode,
            "error_type": type(exc).__name__,
            "status_code": status_code,
            "error_message": str(exc),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1

    output: dict[str, object] = {
        "ok": result.ok,
        "source": "live_api",
        "model": result.model,
        "mode": result.mode,
        "request_id": result.request_id,
        "language_code": result.language_code,
        "language_probability": result.language_probability,
        "latency_ms": result.latency_ms,
        "transcript": result.transcript,
        "transcript_polarity": detect_polarity(result.transcript).value,
    }
    if args.expected_text is not None:
        output["expected_text"] = args.expected_text
        output["expected_polarity"] = detect_polarity(args.expected_text).value
        output["polarity_matches_expected"] = (
            detect_polarity(result.transcript) == detect_polarity(args.expected_text)
        )

    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

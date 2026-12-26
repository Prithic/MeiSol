#!/usr/bin/env python3
"""Authenticated smoke test for Sarvam 105B structured intent extraction.

Reuses `meisol.intent.extract_intent` and checks output deterministically with
`meisol.verify_action()`. All actions are simulated only.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from meisol.config import SarvamConfig  # noqa: E402
from meisol.contracts import verify_action  # noqa: E402
from meisol.intent import extract_intent  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a live Sarvam 105B structured intent extraction smoke test."
    )
    parser.add_argument(
        "--text",
        required=True,
        help="Input transcript text to extract a structured proposed action from.",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Override SARVAM_LLM_MODEL (default: sarvam-105b).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        config = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
    except (RuntimeError, ValueError) as exc:
        print(f"CONFIG_ERROR: {exc}", file=sys.stderr)
        return 2

    if args.model:
        config = SarvamConfig(
            api_key=config.api_key,
            stt_model=config.stt_model,
            stt_mode=config.stt_mode,
            stt_language_code=config.stt_language_code,
            timeout_seconds=config.timeout_seconds,
            llm_model=args.model,
        )

    try:
        intent = extract_intent(args.text, config)
    except Exception as exc:
        print(
            json.dumps(
                {
                    "ok": False,
                    "source": "live_api",
                    "model": config.llm_model,
                    "error_type": type(exc).__name__,
                    "status_code": getattr(exc, "status_code", None),
                    "error_message": str(exc),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1

    verification = verify_action(args.text, intent.proposed_action)
    print(
        json.dumps(
            {
                "ok": True,
                "source": "live_api",
                "model": intent.model,
                "latency_ms": intent.latency_ms,
                "input_text": args.text,
                "extracted_intent": intent.raw_json,
                "semantic_verdict": verification.semantic_verdict.value,
                "verification_decision": verification.decision.value,
                "execution_outcome": verification.execution_outcome.value,
                "verification_findings": [
                    {
                        "rule": f.rule,
                        "status": f.status.value,
                        "message": f.message,
                    }
                    for f in verification.findings
                ],
                "simulated_only": verification.simulated_only,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

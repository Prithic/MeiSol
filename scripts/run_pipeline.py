#!/usr/bin/env python3
"""Run the unified MeiSol voice pipeline against a local consented recording.

Flow:
    audio -> Saaras (STT) -> Sarvam 105B (intent) -> MeiSol verification
          -> authorization policy -> fictional SimulatedOrderStore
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
from meisol.pipeline import run_voice_pipeline  # noqa: E402
from meisol.simulator import SimulatedOrderStore  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run unified MeiSol voice pipeline.")
    parser.add_argument("--audio", required=True, type=Path, help="Local consented audio file.")
    parser.add_argument("--session-id", default="cli-session-1", help="Session identifier.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        config = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
    except (RuntimeError, ValueError) as exc:
        print(f"CONFIG_ERROR: {exc}", file=sys.stderr)
        return 2

    store = SimulatedOrderStore()
    try:
        result = run_voice_pipeline(
            args.audio,
            config=config,
            store=store,
            session_id=args.session_id,
        )
    except FileNotFoundError as exc:
        print(f"AUDIO_ERROR: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(
            json.dumps(
                {
                    "ok": False,
                    "source": "live_api",
                    "error_type": type(exc).__name__,
                    "status_code": getattr(exc, "status_code", None),
                    "error_message": str(exc),
                },
                indent=2,
            )
        )
        return 1

    print(
        json.dumps(
            {
                "ok": True,
                "source": result.source,
                "session_id": args.session_id,
                "stt": {
                    "model": result.stt_result.model if result.stt_result else None,
                    "request_id": result.stt_result.request_id if result.stt_result else None,
                    "language_code": result.stt_result.language_code if result.stt_result else None,
                    "latency_ms": result.stt_result.latency_ms if result.stt_result else None,
                    "transcript": result.transcript,
                },
                "intent": {
                    "model": result.intent_result.model if result.intent_result else None,
                    "latency_ms": result.intent_result.latency_ms if result.intent_result else None,
                    "proposed_action": result.intent_result.raw_json if result.intent_result else None,
                },
                "verification": {
                    "semantic_verdict": result.verification.semantic_verdict.value,
                    "authorization_decision": result.verification.decision.value,
                    "execution_outcome": result.verification.execution_outcome.value,
                    "findings": [
                        {"rule": f.rule, "status": f.status.value, "message": f.message}
                        for f in result.verification.findings
                    ],
                },
                "simulation": {
                    "executed": result.simulation.executed,
                    "state_changed": result.simulation.state_changed,
                    "reason": result.simulation.reason,
                    "state_version_before": result.simulation.state_version_before,
                    "state_version_after": result.simulation.state_version_after,
                },
                "confirmation_prompt": result.confirmation_prompt,
                "total_latency_ms": result.total_latency_ms,
                "simulated_only": True,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

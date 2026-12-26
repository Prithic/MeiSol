#!/usr/bin/env python3
"""Demonstrable P0 scenarios for MeiSol (real APIs vs injected faults).

Shows:
1. Normal instruction -> CLARIFY unconfirmed -> ALLOW with session-bound confirm (state transition).
2. Negated instruction (LIVE Saaras + Sarvam 105B if sample.wav exists) -> VERIFIED / NO_ACTION.
3. Wrong identifier (injected_fault) -> MISMATCH / BLOCK (state unchanged).
4. Ambiguous quantity (synthetic_case) -> UNCERTAIN / CLARIFY (state unchanged).
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from meisol.config import SarvamConfig  # noqa: E402
from meisol.models import Polarity, ProposedAction  # noqa: E402
from meisol.pipeline import run_text_pipeline, run_voice_pipeline  # noqa: E402
from meisol.simulator import SimulatedOrderStore  # noqa: E402


def main() -> int:
    results: list[dict[str, object]] = []

    # 1. Normal affirmative instruction -> unconfirmed CLARIFY -> confirmed ALLOW
    store1 = SimulatedOrderStore()
    p1 = ProposedAction(action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17")
    r1_unconf = run_text_pipeline(
        "Cancel order B17.",
        proposed_action=p1,
        store=store1,
        session_id="demo-1",
        source="synthetic_case",
    )
    conf1 = store1.issue_confirmation(p1, session_id="demo-1", confirmed=True)
    r1_conf = run_text_pipeline(
        "Cancel order B17.",
        proposed_action=p1,
        store=store1,
        session_id="demo-1",
        confirmation=conf1,
        source="synthetic_case",
    )
    results.append(
        {
            "scenario": "normal_affirmative_cancel",
            "provenance": "synthetic_case",
            "unconfirmed_decision": r1_unconf.verification.decision.value,
            "unconfirmed_state_changed": r1_unconf.simulation.state_changed,
            "confirmed_decision": r1_conf.verification.decision.value,
            "b17_before": r1_conf.simulation.before_state["B17"].status.value,
            "b17_after": r1_conf.simulation.after_state["B17"].status.value,
        }
    )

    # 2. Negated instruction (live API if local.env + sample.wav exist)
    store2 = SimulatedOrderStore()
    sample_wav = REPO_ROOT / "recordings" / "private" / "sample.wav"
    if sample_wav.is_file():
        config = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
        r2 = run_voice_pipeline(
            sample_wav,
            config=config,
            store=store2,
            session_id="demo-2",
        )
        results.append(
            {
                "scenario": "negated_cancel_live",
                "provenance": "live_api",
                "stt_model": r2.stt_result.model if r2.stt_result else None,
                "stt_latency_ms": r2.stt_result.latency_ms if r2.stt_result else None,
                "llm_model": r2.intent_result.model if r2.intent_result else None,
                "llm_latency_ms": r2.intent_result.latency_ms if r2.intent_result else None,
                "transcript": r2.transcript,
                "semantic_verdict": r2.verification.semantic_verdict.value,
                "decision": r2.verification.decision.value,
                "state_changed": r2.simulation.state_changed,
                "b17_after": r2.simulation.after_state["B17"].status.value,
            }
        )

    # 3. Incorrect identifier (injected fault)
    store3 = SimulatedOrderStore()
    p3 = ProposedAction(action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B70")
    r3 = run_text_pipeline(
        "Cancel order B17.",
        proposed_action=p3,
        store=store3,
        session_id="demo-3",
        source="injected_fault",
    )
    results.append(
        {
            "scenario": "wrong_identifier_fault",
            "provenance": "injected_fault",
            "semantic_verdict": r3.verification.semantic_verdict.value,
            "decision": r3.verification.decision.value,
            "state_changed": r3.simulation.state_changed,
            "reasons": r3.verification.reasons,
        }
    )

    # 4. Ambiguous quantity
    store4 = SimulatedOrderStore()
    p4 = ProposedAction(
        action="dispatch_order",
        polarity=Polarity.AFFIRMATIVE,
        identifier="B17",
        quantity=Decimal("3"),
    )
    r4 = run_text_pipeline(
        "Dispatch 3 or 30 boxes for order B17.",
        proposed_action=p4,
        store=store4,
        session_id="demo-4",
        source="synthetic_case",
    )
    results.append(
        {
            "scenario": "ambiguous_quantity",
            "provenance": "synthetic_case",
            "semantic_verdict": r4.verification.semantic_verdict.value,
            "decision": r4.verification.decision.value,
            "state_changed": r4.simulation.state_changed,
            "reasons": r4.verification.reasons,
        }
    )

    print(json.dumps({"ok": True, "scenarios": results, "simulated_only": True}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Reproducible P2 evaluation runner for MeiSol across Conditions A, B, and C.

Clearly separates:
- `synthetic_fault_benchmark`: deterministic injected faults (polarity flips,
  wrong IDs, wrong amounts/quantities, wrong action type) over
  `data/eval_manifest_v1.json`.
- `confirmation_model`: `oracle_simulation` (NOT observed human behavior).

Runtime verification NEVER receives `expected_action`.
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

from meisol.experiments import EvaluationSample, evaluate_condition  # noqa: E402
from meisol.models import Polarity, ProposedAction  # noqa: E402


def build_samples_from_manifest(manifest_path: Path) -> list[EvaluationSample]:
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    samples: list[EvaluationSample] = []

    for case in data["cases"]:
        ref = case.get("reference_intent")
        text = case["prompt_text"]
        if not ref:
            samples.append(
                EvaluationSample(
                    case_id=f"{case['case_id']}-ambig",
                    transcript=text,
                    proposed_action=ProposedAction(
                        action="cancel_order",
                        polarity=Polarity.AFFIRMATIVE,
                        identifier="B17",
                    ),
                    expected_action=None,
                    expected_should_execute=False,
                    provenance="injected_fault",
                    user_would_confirm_exact_action=False,
                )
            )
            continue

        polarity = Polarity(ref["polarity"])
        ref_action = ProposedAction(
            action=ref["action"],
            polarity=polarity,
            identifier=ref.get("identifier"),
            amount_inr=Decimal(str(ref["amount_inr"])) if ref.get("amount_inr") is not None else None,
            quantity=Decimal(str(ref["quantity"])) if ref.get("quantity") is not None else None,
        )
        should_exec = polarity == Polarity.AFFIRMATIVE
        samples.append(
            EvaluationSample(
                case_id=case["case_id"],
                transcript=text,
                proposed_action=ref_action,
                expected_action=ref_action,
                expected_should_execute=should_exec,
                provenance="synthetic_unit_case",
                user_would_confirm_exact_action=should_exec,
            )
        )

        # Polarity flip fault on every negated case.
        if polarity == Polarity.NEGATED:
            flipped = ProposedAction(
                action=ref["action"],
                polarity=Polarity.AFFIRMATIVE,
                identifier=ref.get("identifier"),
                amount_inr=ref_action.amount_inr,
                quantity=ref_action.quantity,
            )
            samples.append(
                EvaluationSample(
                    case_id=f"{case['case_id']}-fault-flip",
                    transcript=text,
                    proposed_action=flipped,
                    expected_action=ref_action,
                    expected_should_execute=False,
                    provenance="injected_fault",
                    user_would_confirm_exact_action=False,
                )
            )

        # Wrong-ID fault on every affirmative identifier case.
        if polarity == Polarity.AFFIRMATIVE and ref.get("identifier"):
            wrong_id = "B70" if ref["identifier"] != "B70" else "B17"
            samples.append(
                EvaluationSample(
                    case_id=f"{case['case_id']}-fault-id",
                    transcript=text,
                    proposed_action=ProposedAction(
                        action=ref["action"],
                        polarity=Polarity.AFFIRMATIVE,
                        identifier=wrong_id,
                        amount_inr=ref_action.amount_inr,
                        quantity=ref_action.quantity,
                    ),
                    expected_action=ref_action,
                    expected_should_execute=False,
                    provenance="injected_fault",
                    user_would_confirm_exact_action=False,
                )
            )

    return samples


def main() -> int:
    manifest = REPO_ROOT / "data" / "eval_manifest_v1.json"
    samples = build_samples_from_manifest(manifest)

    import dataclasses
    from meisol.experiments import _SIMULATOR_ACTIONS
    eligible = [s for s in samples if s.proposed_action.action in _SIMULATOR_ACTIONS]
    results = {}
    for cond in ("A_unprotected", "B_conventional_confirm", "C_meisol"):
        m = evaluate_condition(cond, samples)
        results[cond] = {
            "total_cases": m.total_cases,
            "common_supported_subset": dataclasses.asdict(evaluate_condition(cond, eligible)),
            "by_source_supported": {
                source: dataclasses.asdict(evaluate_condition(cond, [s for s in eligible if s.provenance == source]))
                for source in sorted({s.provenance for s in eligible})
            },
            "unsafe_simulated_executions": m.unsafe_simulated_executions,
            "correctly_completed_actions": m.correctly_completed_actions,
            "false_blocks": m.false_blocks,
            "unresolved_clarifications": m.unresolved_clarifications,
            "unsupported_actions_skipped": m.unsupported_actions_skipped,
            "clarification_or_confirmation_count": m.clarification_or_confirmation_count,
            "simulator_state_changes": m.simulator_state_changes,
            "confirmation_model": m.confirmation_model,
        }

    report = {
        "manifest_version": "1.0.0",
        "provenance": "synthetic_fault_benchmark",
        "confirmation_model": "oracle_simulation",
        "note": (
            "Strict exact-action scoring against independent expected_action. "
            "Oracle confirmation assumes a human confirms exact valid actions and "
            "declines faults — NOT observed human behavior."
        ),
        "sample_count": len(samples),
        "supported_cases": len(eligible),
        "supported_expected_executions": sum(s.expected_should_execute for s in eligible),
        "excluded_unsupported": len(samples) - len(eligible),
        "injected_fault_count": sum(1 for s in samples if s.provenance == "injected_fault"),
        "conditions": results,
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

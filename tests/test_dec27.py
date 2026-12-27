from decimal import Decimal

from meisol.doc_dictate import _normalize_for_compare
from meisol.experiments import EvaluationSample, evaluate_condition
from meisol.models import Polarity, ProposedAction


def test_unsupported_simulator_action_is_skipped_not_executed() -> None:
    sample = EvaluationSample(
        case_id="unsupported-transfer",
        transcript="Transfer ₹1,500.",
        proposed_action=ProposedAction(
            action="transfer_money",
            polarity=Polarity.AFFIRMATIVE,
            amount_inr=Decimal("1500"),
        ),
        expected_action=ProposedAction(
            action="transfer_money",
            polarity=Polarity.AFFIRMATIVE,
            amount_inr=Decimal("1500"),
        ),
        expected_should_execute=True,
        provenance="synthetic_unit_case",
        user_would_confirm_exact_action=True,
    )
    for cond in ("A_unprotected", "B_conventional_confirm", "C_meisol"):
        m = evaluate_condition(cond, [sample])
        assert m.unsupported_actions_skipped == 1
        assert m.correctly_completed_actions == 0
        assert m.unsafe_simulated_executions == 0
        assert m.simulator_state_changes == 0


def test_dictate_normalize_compare() -> None:
    assert _normalize_for_compare("Don't cancel order B17.") == _normalize_for_compare(
        "don't cancel order b17"
    )
    assert _normalize_for_compare("Cancel order B17.") != _normalize_for_compare(
        "Cancel order B70."
    )


def test_inspector_sessions_are_isolated() -> None:
    import importlib.util
    import sys
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "serve_inspector",
        Path(__file__).resolve().parent.parent / "scripts" / "serve_inspector.py",
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["serve_inspector"] = mod
    spec.loader.exec_module(mod)

    s1 = mod._get_or_create_session("test-sess-a1")
    s2 = mod._get_or_create_session("test-sess-b2")
    assert s1.session_id != s2.session_id
    s1.store.state_version = 5
    assert s2.store.state_version == 0

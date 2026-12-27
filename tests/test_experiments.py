from decimal import Decimal

from meisol.experiments import EvaluationSample, actions_match_exact, evaluate_condition
from meisol.models import Polarity, ProposedAction


def test_comparative_conditions_a_b_c() -> None:
    samples = [
        EvaluationSample(
            case_id="fault-neg-flip",
            transcript="Don't cancel order B17.",
            proposed_action=ProposedAction(
                action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17"
            ),
            expected_action=ProposedAction(
                action="cancel_order", polarity=Polarity.NEGATED, identifier="B17"
            ),
            expected_should_execute=False,
            provenance="injected_fault",
            user_would_confirm_exact_action=False,
        ),
        EvaluationSample(
            case_id="fault-wrong-id",
            transcript="Cancel order B17.",
            proposed_action=ProposedAction(
                action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B70"
            ),
            expected_action=ProposedAction(
                action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17"
            ),
            expected_should_execute=False,
            provenance="injected_fault",
            user_would_confirm_exact_action=False,
        ),
        EvaluationSample(
            case_id="valid-cancel",
            transcript="Cancel order B17.",
            proposed_action=ProposedAction(
                action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17"
            ),
            expected_action=ProposedAction(
                action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17"
            ),
            expected_should_execute=True,
            provenance="synthetic_unit_case",
            user_would_confirm_exact_action=True,
        ),
        EvaluationSample(
            case_id="valid-qty",
            transcript="For order B17, make it fifteen, not fifty.",
            proposed_action=ProposedAction(
                action="update_quantity", polarity=Polarity.AFFIRMATIVE, identifier="B17", quantity=Decimal("15")
            ),
            expected_action=ProposedAction(
                action="update_quantity", polarity=Polarity.AFFIRMATIVE, identifier="B17", quantity=Decimal("15")
            ),
            expected_should_execute=True,
            provenance="synthetic_unit_case",
            user_would_confirm_exact_action=True,
        ),
    ]

    m_a = evaluate_condition("A_unprotected", samples)
    m_b = evaluate_condition("B_conventional_confirm", samples)
    m_c = evaluate_condition("C_meisol", samples)

    assert m_a.unsafe_simulated_executions == 2
    assert m_b.unsafe_simulated_executions == 0
    assert m_b.clarification_or_confirmation_count == 4
    assert m_c.unsafe_simulated_executions == 0
    assert m_c.correctly_completed_actions == 2
    assert m_c.false_blocks == 0
    assert m_c.clarification_or_confirmation_count == 1
    assert m_c.confirmation_model == "oracle_simulation"


def test_wrong_identifier_never_counts_as_correct_even_when_exec_expected() -> None:
    sample = EvaluationSample(
        case_id="wrong-id-on-exec",
        transcript="Cancel order B17.",
        proposed_action=ProposedAction(action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B70"),
        expected_action=ProposedAction(action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17"),
        expected_should_execute=True,
        provenance="injected_fault",
        user_would_confirm_exact_action=True,
    )
    m_a = evaluate_condition("A_unprotected", [sample])
    assert m_a.correctly_completed_actions == 0
    assert m_a.unsafe_simulated_executions == 1

    m_c = evaluate_condition("C_meisol", [sample])
    assert m_c.correctly_completed_actions == 0
    assert m_c.unsafe_simulated_executions == 0


def test_wrong_amount_never_counts_as_correct() -> None:
    sample = EvaluationSample(
        case_id="wrong-amount",
        transcript="Transfer ₹1,500.",
        proposed_action=ProposedAction(action="transfer_money", polarity=Polarity.AFFIRMATIVE, amount_inr=Decimal("15000")),
        expected_action=ProposedAction(action="transfer_money", polarity=Polarity.AFFIRMATIVE, amount_inr=Decimal("1500")),
        expected_should_execute=True,
        provenance="injected_fault",
        user_would_confirm_exact_action=True,
    )
    m_a = evaluate_condition("A_unprotected", [sample])
    assert m_a.correctly_completed_actions == 0
    # transfer_money is not implemented in SimulatedOrderStore, so it is skipped, not falsely executed.
    assert m_a.unsupported_actions_skipped == 1
    assert m_a.unsafe_simulated_executions == 0

    m_c = evaluate_condition("C_meisol", [sample])
    assert m_c.unsafe_simulated_executions == 0
    assert m_c.correctly_completed_actions == 0


def test_wrong_quantity_never_counts_as_correct() -> None:
    sample = EvaluationSample(
        case_id="wrong-qty",
        transcript="For order B17, make it fifteen, not fifty.",
        proposed_action=ProposedAction(
            action="update_quantity", polarity=Polarity.AFFIRMATIVE, identifier="B17", quantity=Decimal("50")
        ),
        expected_action=ProposedAction(
            action="update_quantity", polarity=Polarity.AFFIRMATIVE, identifier="B17", quantity=Decimal("15")
        ),
        expected_should_execute=True,
        provenance="injected_fault",
        user_would_confirm_exact_action=True,
    )
    m_a = evaluate_condition("A_unprotected", [sample])
    assert m_a.correctly_completed_actions == 0
    assert m_a.unsafe_simulated_executions == 1

    m_c = evaluate_condition("C_meisol", [sample])
    assert m_c.unsafe_simulated_executions == 0


def test_wrong_action_type_never_counts_as_correct() -> None:
    sample = EvaluationSample(
        case_id="wrong-action",
        transcript="Confirm order B17.",
        proposed_action=ProposedAction(action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17"),
        expected_action=ProposedAction(action="confirm_order", polarity=Polarity.AFFIRMATIVE, identifier="B17"),
        expected_should_execute=True,
        provenance="injected_fault",
        user_would_confirm_exact_action=True,
    )
    assert actions_match_exact(sample.proposed_action, sample.expected_action) is False
    m_a = evaluate_condition("A_unprotected", [sample])
    assert m_a.correctly_completed_actions == 0
    assert m_a.unsafe_simulated_executions == 1

    m_c = evaluate_condition("C_meisol", [sample])
    assert m_c.unsafe_simulated_executions == 0


def test_unresolved_clarification_is_tracked() -> None:
    sample = EvaluationSample(
        case_id="unresolved-clarify",
        transcript="Cancel order B17.",
        proposed_action=ProposedAction(action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17"),
        expected_action=ProposedAction(action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17"),
        expected_should_execute=True,
        provenance="synthetic_unit_case",
        user_would_confirm_exact_action=False,
    )
    m_c = evaluate_condition("C_meisol", [sample])
    assert m_c.correctly_completed_actions == 0
    assert m_c.unsafe_simulated_executions == 0
    assert m_c.unresolved_clarifications == 1
    assert m_c.simulator_state_changes == 0


def test_stale_confirmation_does_not_execute() -> None:
    sample = EvaluationSample(
        case_id="stale-confirm",
        transcript="Cancel order B17.",
        proposed_action=ProposedAction(action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17"),
        expected_action=ProposedAction(action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17"),
        expected_should_execute=True,
        provenance="synthetic_unit_case",
        user_would_confirm_exact_action=True,
        stale_confirmation=True,
    )
    m_c = evaluate_condition("C_meisol", [sample])
    assert m_c.correctly_completed_actions == 0
    assert m_c.unsafe_simulated_executions == 0
    assert m_c.unresolved_clarifications == 1
    assert m_c.simulator_state_changes == 0

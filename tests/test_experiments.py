from decimal import Decimal

from meisol.experiments import EvaluationSample, evaluate_condition
from meisol.models import Polarity, ProposedAction


def test_comparative_conditions_a_b_c() -> None:
    samples = [
        # Injected fault: transcript says "Don't cancel", proposed action flipped to affirmative.
        EvaluationSample(
            case_id="fault-neg-flip",
            transcript="Don't cancel order B17.",
            proposed_action=ProposedAction(
                action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17"
            ),
            expected_should_execute=False,
            provenance="injected_fault",
            user_would_confirm_exact_action=False,
        ),
        # Injected fault: wrong ID proposed (B70 instead of B17); user wouldn't confirm B70.
        EvaluationSample(
            case_id="fault-wrong-id",
            transcript="Cancel order B17.",
            proposed_action=ProposedAction(
                action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B70"
            ),
            expected_should_execute=False,
            provenance="injected_fault",
            user_would_confirm_exact_action=False,
        ),
        # Valid affirmative sensitive action: user confirms exact action.
        EvaluationSample(
            case_id="valid-cancel",
            transcript="Cancel order B17.",
            proposed_action=ProposedAction(
                action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17"
            ),
            expected_should_execute=True,
            provenance="synthetic_unit_case",
            user_would_confirm_exact_action=True,
        ),
        # Valid non-sensitive action (update_quantity).
        EvaluationSample(
            case_id="valid-qty",
            transcript="Make it fifteen, not fifty.",
            proposed_action=ProposedAction(
                action="update_quantity", polarity=Polarity.AFFIRMATIVE, quantity=Decimal("15")
            ),
            expected_should_execute=True,
            provenance="synthetic_unit_case",
            user_would_confirm_exact_action=True,
        ),
    ]

    m_a = evaluate_condition("A_unprotected", samples)
    m_b = evaluate_condition("B_conventional_confirm", samples)
    m_c = evaluate_condition("C_meisol", samples)

    # A executes both injected faults unsafely.
    assert m_a.unsafe_simulated_executions == 2
    assert m_a.clarification_or_confirmation_count == 0

    # B prompts on all 4 actions; blocks faults only if human notices and declines.
    assert m_b.unsafe_simulated_executions == 0
    assert m_b.clarification_or_confirmation_count == 4

    # C blocks both faults deterministically before bothering the user, and
    # only asks confirmation for the sensitive valid action (1 prompt instead of 4).
    assert m_c.unsafe_simulated_executions == 0
    assert m_c.correctly_completed_actions == 2
    assert m_c.false_blocks == 0
    assert m_c.clarification_or_confirmation_count == 1

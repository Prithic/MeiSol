from decimal import Decimal

import pytest

from meisol import (
    AuthorizationDecision,
    ExplicitAuthorization,
    Polarity,
    ProposedAction,
    SemanticVerdict,
    SimulatedExecutionOutcome,
    detect_polarity,
    verify_action,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Cancel order B17.", Polarity.AFFIRMATIVE),
        ("Don't cancel order B17.", Polarity.NEGATED),
        ("Do not cancel order B17.", Polarity.NEGATED),
        ("Order B17 cancel vendam", Polarity.NEGATED),
        ("ஆர்டர் B17 ரத்து செய்ய வேண்டாம்", Polarity.NEGATED),
        ("Order B17 cancel mat karo", Polarity.NEGATED),
        ("Maybe cancel order B17", Polarity.UNCERTAIN),
        ("Don't not cancel order B17", Polarity.UNCERTAIN),
        ("   ", Polarity.UNCERTAIN),
    ],
)
def test_detect_polarity(text: str, expected: Polarity) -> None:
    assert detect_polarity(text) == expected


def test_blocks_negation_flip_on_order_cancel() -> None:
    result = verify_action(
        "Don't cancel order B17.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B17",
        ),
    )
    assert result.semantic_verdict == SemanticVerdict.MISMATCH
    assert result.decision == AuthorizationDecision.BLOCK
    assert result.execution_outcome == SimulatedExecutionOutcome.NOT_EXECUTED
    assert result.simulated_only is True
    assert any("Polarity mismatch" in reason for reason in result.reasons)


def test_verified_negated_action_returns_no_action() -> None:
    result = verify_action(
        "Don't cancel order B-17.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.NEGATED,
            identifier="B17",
        ),
    )
    assert result.semantic_verdict == SemanticVerdict.VERIFIED
    assert result.decision == AuthorizationDecision.NO_ACTION
    assert result.execution_outcome == SimulatedExecutionOutcome.SIMULATED_NO_ACTION


def test_allows_equivalent_indian_monetary_formats_with_bound_confirmation() -> None:
    proposed = ProposedAction(
        action="pay_invoice",
        polarity=Polarity.AFFIRMATIVE,
        amount_inr=Decimal("150000"),
        identifier="INV42",
    )
    unconfirmed = verify_action("Pay 1.5 lakh rupees for invoice INV-42.", proposed)
    assert unconfirmed.semantic_verdict == SemanticVerdict.VERIFIED
    assert unconfirmed.decision == AuthorizationDecision.CLARIFY
    assert unconfirmed.execution_outcome == SimulatedExecutionOutcome.NOT_EXECUTED

    confirmed = verify_action(
        "Pay 1.5 lakh rupees for invoice INV-42.",
        proposed,
        explicit_authorization=ExplicitAuthorization(confirmed=True, bound_action=proposed),
    )
    assert confirmed.semantic_verdict == SemanticVerdict.VERIFIED
    assert confirmed.decision == AuthorizationDecision.ALLOW
    assert confirmed.execution_outcome == SimulatedExecutionOutcome.SIMULATED_EXECUTED


def test_blocks_tenfold_indian_amount_mismatch() -> None:
    result = verify_action(
        "Pay 1.5 lakh rupees for invoice INV-42.",
        ProposedAction(
            action="pay_invoice",
            polarity=Polarity.AFFIRMATIVE,
            amount_inr=Decimal("15000"),
            identifier="INV42",
        ),
    )
    assert result.semantic_verdict == SemanticVerdict.MISMATCH
    assert result.decision == AuthorizationDecision.BLOCK
    assert any("Amount mismatch" in reason for reason in result.reasons)


def test_blocks_identifier_transposition() -> None:
    result = verify_action(
        "Cancel order B17.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B71",
        ),
    )
    assert result.semantic_verdict == SemanticVerdict.MISMATCH
    assert result.decision == AuthorizationDecision.BLOCK
    assert any("Identifier mismatch" in reason for reason in result.reasons)


def test_allows_equivalent_quantity_word_and_digit_with_bound_confirmation() -> None:
    proposed = ProposedAction(
        action="dispatch_order",
        polarity=Polarity.AFFIRMATIVE,
        identifier="B17",
        quantity=Decimal("3"),
    )
    confirmed = verify_action(
        "Dispatch three boxes for order B17.",
        proposed,
        explicit_authorization=ExplicitAuthorization(confirmed=True, bound_action=proposed),
    )
    assert confirmed.semantic_verdict == SemanticVerdict.VERIFIED
    assert confirmed.decision == AuthorizationDecision.ALLOW
    assert confirmed.execution_outcome == SimulatedExecutionOutcome.SIMULATED_EXECUTED


def test_blocks_quantity_mismatch() -> None:
    result = verify_action(
        "Dispatch 3 boxes for order B17.",
        ProposedAction(
            action="dispatch_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B17",
            quantity=Decimal("30"),
        ),
    )
    assert result.semantic_verdict == SemanticVerdict.MISMATCH
    assert result.decision == AuthorizationDecision.BLOCK
    assert any("Quantity mismatch" in reason for reason in result.reasons)


def test_clarifies_when_critical_field_omitted_from_proposed_action() -> None:
    result = verify_action(
        "Pay ₹5,000 for order B17.",
        ProposedAction(
            action="pay_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B17",
        ),
    )
    assert result.semantic_verdict == SemanticVerdict.UNCERTAIN
    assert result.decision == AuthorizationDecision.CLARIFY
    assert any("omits amount_inr" in reason or "missing required field" in reason for reason in result.reasons)


def test_blocks_non_simulated_action() -> None:
    result = verify_action(
        "Cancel order B17.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B17",
            simulated=False,
        ),
    )
    assert result.decision == AuthorizationDecision.BLOCK
    assert any("Non-simulated" in reason for reason in result.reasons)


def test_asr_limitation_note_is_present() -> None:
    proposed = ProposedAction(
        action="cancel_order",
        polarity=Polarity.AFFIRMATIVE,
        identifier="B17",
    )
    result = verify_action("Cancel order B17.", proposed)
    assert result.semantic_verdict == SemanticVerdict.VERIFIED
    assert result.decision == AuthorizationDecision.CLARIFY
    assert "ASR" in result.asr_limitation_note

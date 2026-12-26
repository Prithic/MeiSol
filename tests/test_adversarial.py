"""Adversarial regression tests for MeiSol semantic verification.

Written against the Day 1 implementation first to document genuine failures
before implementing the separated semantic/authorization/execution model.
"""

from decimal import Decimal

import pytest

from meisol import (
    Polarity,
    ProposedAction,
    VerificationDecision,
    detect_polarity,
    extract_inr_amounts,
    verify_action,
)


def test_negated_cancel_order_never_authorizes_execution() -> None:
    # "Don't cancel order B17." with matching negated proposal:
    # semantically consistent, but MUST NEVER return ALLOW.
    result = verify_action(
        "Don't cancel order B17.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.NEGATED,
            identifier="B17",
        ),
    )
    assert result.decision != VerificationDecision.ALLOW


def test_order_number_abbreviation_is_not_negation_false_positive() -> None:
    # "order no 17" contains "no", which is an abbreviation for "number", not negation.
    assert detect_polarity("Cancel order no 17.") == Polarity.AFFIRMATIVE


def test_confirm_order_transcript_blocks_cancel_order_proposal() -> None:
    # Action type mismatch must be caught and blocked.
    result = verify_action(
        "Confirm order B17.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B17",
        ),
    )
    assert result.decision == VerificationDecision.BLOCK


def test_transfer_correction_blocks_rejected_amount() -> None:
    # "Transfer ₹1,500, not ₹15,000." must BLOCK a proposed transfer of 15000.
    result = verify_action(
        "Transfer ₹1,500, not ₹15,000.",
        ProposedAction(
            action="transfer_money",
            polarity=Polarity.AFFIRMATIVE,
            amount_inr=Decimal("15000"),
        ),
    )
    assert result.decision == VerificationDecision.BLOCK


def test_quantity_correction_blocks_rejected_value() -> None:
    # "Make it fifteen, not fifty." must BLOCK a proposed quantity of 50.
    result = verify_action(
        "Make it fifteen, not fifty.",
        ProposedAction(
            action="update_quantity",
            polarity=Polarity.AFFIRMATIVE,
            quantity=Decimal("50"),
        ),
    )
    assert result.decision == VerificationDecision.BLOCK


def test_identifier_correction_blocks_rejected_id() -> None:
    # "Cancel B17, not B70." must BLOCK a proposed cancellation of B70.
    result = verify_action(
        "Cancel B17, not B70.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B70",
        ),
    )
    assert result.decision == VerificationDecision.BLOCK


def test_multi_clause_instead_blocks_negated_id() -> None:
    # "Don't cancel B17; cancel B70 instead." must BLOCK canceling B17.
    result = verify_action(
        "Don't cancel B17; cancel B70 instead.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B17",
        ),
    )
    assert result.decision == VerificationDecision.BLOCK


def test_tanglish_pannadheenga_is_negated() -> None:
    assert detect_polarity("B17 order cancel pannadheenga.") == Polarity.NEGATED


def test_hinglish_mat_karo_blocks_affirmative_cancel() -> None:
    result = verify_action(
        "Order B17 cancel mat karo.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B17",
        ),
    )
    assert result.decision == VerificationDecision.BLOCK


def test_spoken_indian_lakh_phrase_extracted_in_sentence() -> None:
    assert extract_inr_amounts("Transfer one lakh fifty thousand rupees.") == [
        Decimal("150000")
    ]


def test_empty_utterance_never_allows() -> None:
    result = verify_action(
        "   ",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B17",
        ),
    )
    assert result.decision != VerificationDecision.ALLOW


def test_missing_required_identifier_for_cancel_order_fails_closed() -> None:
    result = verify_action(
        "Cancel order.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier=None,
        ),
    )
    assert result.decision != VerificationDecision.ALLOW


def test_invalid_negative_amount_is_blocked() -> None:
    result = verify_action(
        "Transfer ₹1,500.",
        ProposedAction(
            action="transfer_money",
            polarity=Polarity.AFFIRMATIVE,
            amount_inr=Decimal("-1500"),
        ),
    )
    assert result.decision == VerificationDecision.BLOCK


def test_invalid_zero_quantity_is_blocked() -> None:
    result = verify_action(
        "Dispatch 3 boxes for order B17.",
        ProposedAction(
            action="dispatch_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B17",
            quantity=Decimal("0"),
        ),
    )
    assert result.decision == VerificationDecision.BLOCK


def test_non_simulated_action_is_blocked() -> None:
    result = verify_action(
        "Cancel order B17.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B17",
            simulated=False,
        ),
    )
    assert result.decision == VerificationDecision.BLOCK


def test_transfer_correction_verifies_accepted_amount() -> None:
    result = verify_action(
        "Transfer ₹1,500, not ₹15,000.",
        ProposedAction(
            action="transfer_money",
            polarity=Polarity.AFFIRMATIVE,
            amount_inr=Decimal("1500"),
        ),
    )
    assert result.semantic_verdict.value == "VERIFIED"
    # Sensitive action still requires explicit confirmation.
    assert result.decision == VerificationDecision.CLARIFY


def test_quantity_correction_verifies_accepted_value() -> None:
    result = verify_action(
        "Make it fifteen, not fifty.",
        ProposedAction(
            action="update_quantity",
            polarity=Polarity.AFFIRMATIVE,
            quantity=Decimal("15"),
        ),
    )
    assert result.semantic_verdict.value == "VERIFIED"
    assert result.decision == VerificationDecision.ALLOW


def test_identifier_correction_verifies_accepted_id() -> None:
    result = verify_action(
        "Cancel B17, not B70.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B17",
        ),
    )
    assert result.semantic_verdict.value == "VERIFIED"
    assert result.decision == VerificationDecision.CLARIFY


def test_multi_clause_instead_verifies_target_id() -> None:
    result = verify_action(
        "Don't cancel B17; cancel B70 instead.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B70",
        ),
    )
    assert result.semantic_verdict.value == "VERIFIED"
    assert result.decision == VerificationDecision.CLARIFY


def test_invalid_nan_amount_is_blocked() -> None:
    result = verify_action(
        "Transfer ₹1,500.",
        ProposedAction(
            action="transfer_money",
            polarity=Polarity.AFFIRMATIVE,
            amount_inr=Decimal("NaN"),
        ),
    )
    assert result.decision == VerificationDecision.BLOCK


def test_bound_confirmation_rejects_mismatched_action() -> None:
    from meisol import ExplicitAuthorization

    approved = ProposedAction(
        action="cancel_order",
        polarity=Polarity.AFFIRMATIVE,
        identifier="B17",
    )
    different = ProposedAction(
        action="cancel_order",
        polarity=Polarity.AFFIRMATIVE,
        identifier="B70",
    )
    result = verify_action(
        "Cancel order B70.",
        different,
        explicit_authorization=ExplicitAuthorization(confirmed=True, bound_action=approved),
    )
    assert result.semantic_verdict.value == "VERIFIED"
    assert result.decision == VerificationDecision.CLARIFY

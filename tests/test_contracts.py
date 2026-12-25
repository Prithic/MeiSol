from decimal import Decimal

import pytest

from meisol import (
    Polarity,
    ProposedAction,
    VerificationDecision,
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
    assert result.decision == VerificationDecision.BLOCK
    assert result.simulated_only is True
    assert any("Polarity mismatch" in reason for reason in result.reasons)


def test_allows_matching_negated_action() -> None:
    result = verify_action(
        "Don't cancel order B-17.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.NEGATED,
            identifier="B17",
        ),
    )
    assert result.decision == VerificationDecision.ALLOW
    assert result.reasons == []


def test_allows_equivalent_indian_monetary_formats() -> None:
    result = verify_action(
        "Pay 1.5 lakh rupees for invoice INV-42.",
        ProposedAction(
            action="pay_invoice",
            polarity=Polarity.AFFIRMATIVE,
            amount_inr=Decimal("150000"),
            identifier="INV42",
        ),
    )
    assert result.decision == VerificationDecision.ALLOW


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
    assert result.decision == VerificationDecision.BLOCK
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
    assert result.decision == VerificationDecision.BLOCK
    assert any("Identifier mismatch" in reason for reason in result.reasons)


def test_allows_equivalent_quantity_word_and_digit() -> None:
    result = verify_action(
        "Dispatch three boxes for order B17.",
        ProposedAction(
            action="dispatch_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B17",
            quantity=Decimal("3"),
        ),
    )
    assert result.decision == VerificationDecision.ALLOW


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
    assert result.decision == VerificationDecision.BLOCK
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
    assert result.decision == VerificationDecision.CLARIFY
    assert any("omits amount_inr" in reason for reason in result.reasons)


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
    assert result.decision == VerificationDecision.BLOCK
    assert any("Non-simulated" in reason for reason in result.reasons)


def test_asr_limitation_note_is_present() -> None:
    # Even if transcript itself lost "don't", transcript-vs-proposed returns ALLOW,
    # so the limitation must remain explicitly surfaced.
    result = verify_action(
        "Cancel order B17.",
        ProposedAction(
            action="cancel_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B17",
        ),
    )
    assert result.decision == VerificationDecision.ALLOW
    assert "ASR" in result.asr_limitation_note

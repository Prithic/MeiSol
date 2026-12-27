"""Regression tests for MeiSol Business multilingual commands, ambiguity, and receipts."""

import pytest

from meisol.business import Desk, DeskError


@pytest.mark.parametrize(
    ("phrase", "expected_code", "expected_qty"),
    [
        ("Dispatch 15 pieces for B17", "B17", 15),
        ("Send 15 pcs for order B17", "B17", 15),
        ("B17 order-la 15 pieces dispatch pannunga", "B17", 15),
        ("B17 ஆர்டருக்கு 15 பீஸ் அனுப்புங்க", "B17", 15),
        ("B17 के लिए 15 पीस भेजो", "B17", 15),
        ("Order B17 ke liye 15 piece bhejo", "B17", 15),
        ("Dispatch 15 pieces, not 50, for B17", "B17", 15),
    ],
)
def test_multilingual_dispatch_commands_stage_correctly(phrase: str, expected_code: str, expected_qty: int) -> None:
    desk = Desk()
    res = desk.operate("command", {"text": phrase}, "s1", 120)
    assert res["review"] is not None
    assert res["review"]["kind"] == "dispatch"
    assert res["review"]["code"] == expected_code
    assert res["review"]["qty"] == expected_qty
    # State must remain unchanged until explicit approval.
    assert desk.orders["B17"]["sent"] == 40


@pytest.mark.parametrize(
    "phrase",
    [
        "Don't dispatch 15 pieces for B17",
        "B17 order cancel pannadheenga",
        "B17 ஆர்டர் அனுப்பாதீங்க",
        "B17 का ऑर्डर मत भेजो",
        "B17 order dispatch చేయకండి",
        "B17 order dispatch ಮಾಡಬೇಡಿ",
        "B17 order dispatch ചെയ്യരുത്",
    ],
)
def test_multilingual_negations_never_stage_dispatch(phrase: str) -> None:
    desk = Desk()
    res = desk.operate("command", {"text": phrase}, "s1", 120)
    assert res["review"] is None
    assert "negative" in res["message"].lower()
    assert desk.orders["B17"]["sent"] == 40


def test_ambiguous_multiple_orders_or_quantities_never_stage() -> None:
    desk = Desk()
    r1 = desk.operate("command", {"text": "Dispatch 15 pieces for B17 or B70"}, "s1", 120)
    assert r1["review"] is None and "multiple orders" in r1["message"].lower()

    r2 = desk.operate("command", {"text": "Dispatch 15 or 50 pieces for B17"}, "s1", 120)
    assert r2["review"] is None and "multiple quantities" in r2["message"].lower()


@pytest.mark.parametrize(
    "phrase",
    [
        "Dispatch 0 pieces for B17",
        "Dispatch -10 pieces for B17",
        "Dispatch 15.5 pieces for B17",
    ],
)
def test_zero_negative_or_decimal_quantities_rejected(phrase: str) -> None:
    desk = Desk()
    res = desk.operate("command", {"text": phrase}, "s1", 120)
    assert res["review"] is None
    assert desk.orders["B17"]["sent"] == 40


def test_sequential_dispatches_track_remaining_and_block_overflow() -> None:
    desk = Desk()
    # B71 has 80 total, 60 sent -> 20 remaining.
    s1 = desk.operate("command", {"text": "Dispatch 15 pieces for B71"}, "s1", 120)
    d1 = desk.operate("decision", {"token": s1["review"]["token"], "approve": True}, "s1", 120)
    assert desk.orders["B71"]["sent"] == 75
    assert "5 pieces remaining" in d1["message"]

    # Trying to dispatch 10 more must be blocked (only 5 remain).
    blk = desk.operate("command", {"text": "Dispatch 10 pieces for B71"}, "s1", 120)
    assert blk["review"] is None
    assert "blocked" in blk["message"].lower()
    assert desk.orders["B71"]["sent"] == 75

    # Exported receipts reflect exact committed state without secrets.
    exported = desk.export_receipts()
    assert exported["simulated_only"] is True
    assert exported["confidential_data_included"] is False
    assert exported["state_version"] == 1
    assert exported["receipts"][0]["detail"] == "60/80 → 75/80"

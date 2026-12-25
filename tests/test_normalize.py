from decimal import Decimal

import pytest

from meisol.normalize import (
    extract_identifiers,
    extract_inr_amounts,
    extract_quantities,
    normalize_identifier,
    normalize_inr_amount,
    normalize_quantity,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("₹1,50,000", Decimal("150000")),
        ("1.5 lakh", Decimal("150000")),
        ("1.5 lakhs", Decimal("150000")),
        ("Rs. 1,50,000", Decimal("150000")),
        ("150000 INR", Decimal("150000")),
        ("2 crores", Decimal("20000000")),
        ("50 paise", Decimal("0.5")),
        ("2.5k", Decimal("2500")),
        ("two lakh fifty thousand rupees", Decimal("250000")),
        ("fifteen hundred", Decimal("1500")),
    ],
)
def test_normalize_inr_amount_equivalences(raw: str, expected: Decimal) -> None:
    assert normalize_inr_amount(raw) == expected


def test_extract_inr_amounts_from_sentence() -> None:
    assert extract_inr_amounts("Transfer ₹1,50,000 to vendor") == [Decimal("150000")]
    assert extract_inr_amounts("Pay 1.5 lakh rupees today") == [Decimal("150000")]


def test_normalize_inr_amount_rejects_empty() -> None:
    with pytest.raises(ValueError):
        normalize_inr_amount("   ")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("order B17", "B17"),
        ("order B-17", "B17"),
        ("Order #B 17", "B17"),
        ("bundle b-17", "B17"),
        ("B17", "B17"),
    ],
)
def test_normalize_identifier_equivalences(raw: str, expected: str) -> None:
    assert normalize_identifier(raw) == expected


def test_extract_identifiers_distinguishes_transposed_ids() -> None:
    assert extract_identifiers("Don't cancel order B17.") == ["B17"]
    assert extract_identifiers("Cancel order B71.") == ["B71"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("3", Decimal("3")),
        ("three units", Decimal("3")),
        ("3 pcs", Decimal("3")),
        ("twelve boxes", Decimal("12")),
    ],
)
def test_normalize_quantity_equivalences(raw: str, expected: Decimal) -> None:
    assert normalize_quantity(raw) == expected


def test_extract_quantities_in_order() -> None:
    assert extract_quantities("Send three boxes and 12 packets") == [
        Decimal("3"),
        Decimal("12"),
    ]

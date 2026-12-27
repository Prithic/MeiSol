import pytest

from meisol.contracts import detect_polarity
from meisol.models import Polarity
from meisol.normalize import normalize_identifier


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("b17", "B17"),
        ("B-17", "B17"),
        ("order B 17", "B17"),
        ("Order #b-17", "B17"),
    ],
)
def test_harmless_identifier_formatting_canonicalizes(raw: str, expected: str) -> None:
    assert normalize_identifier(raw) == expected


def test_underscore_identifier_corruption_is_rejected() -> None:
    with pytest.raises(ValueError, match="underscore"):
        normalize_identifier("B_17")
    with pytest.raises(ValueError, match="underscore"):
        normalize_identifier("PO_17")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("దయచేసి B17 order cancel చేయకండి.", Polarity.NEGATED),
        ("ದಯವಿಟ್ಟು B17 order cancel ಮಾಡಬೇಡಿ.", Polarity.NEGATED),
        ("B17 order cancel ചെയ്യരുത് please.", Polarity.NEGATED),
        ("B17 order cancel করবেন না।", Polarity.NEGATED),
        ("B17 order cancel નહીં કરો.", Polarity.NEGATED),
        ("B17 order cancel करू नका.", Polarity.NEGATED),
        ("B17 order cancel କରନ୍ତୁ ନାହିଁ।", Polarity.NEGATED),
        ("B17 order cancel ਨਾ ਕਰੋ।", Polarity.NEGATED),
        ("Cancel order B17.", Polarity.AFFIRMATIVE),
        ("Confirm order B17.", Polarity.AFFIRMATIVE),
    ],
)
def test_expanded_indic_polarity(text: str, expected: Polarity) -> None:
    assert detect_polarity(text) == expected

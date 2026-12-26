from decimal import Decimal

from meisol.contracts import verify_action
from meisol.models import AuthorizationDecision, Polarity, ProposedAction, SemanticVerdict
from meisol.normalize import extract_quantities
from meisol.translate import _critical_tokens
from meisol.tts import detect_audio_format


def test_paired_ambiguous_quantities_return_clarify() -> None:
    assert extract_quantities("Dispatch 3 or 30 boxes for order B17.") == [
        Decimal("3"),
        Decimal("30"),
    ]
    result = verify_action(
        "Dispatch 3 or 30 boxes for order B17.",
        ProposedAction(
            action="dispatch_order",
            polarity=Polarity.AFFIRMATIVE,
            identifier="B17",
            quantity=Decimal("3"),
        ),
    )
    assert result.semantic_verdict == SemanticVerdict.UNCERTAIN
    assert result.decision == AuthorizationDecision.CLARIFY


def test_translate_critical_tokens_extracts_ids_and_numbers() -> None:
    assert _critical_tokens("Please confirm before I cancel order B17 for 1,500.") == [
        "B17",
        "1500",
    ]


def test_public_tts_detect_audio_format() -> None:
    assert detect_audio_format(b"RIFF\x00\x00\x00\x00WAVE") == "wav"
    assert detect_audio_format(b"ID3\x04\x00") == "mp3"
    assert detect_audio_format(b"unknown") == "unknown"

import json
from decimal import Decimal
from pathlib import Path

import pytest

from meisol.intent import parse_intent_payload
from meisol.models import AuthorizationDecision, Polarity, ProposedAction
from meisol.pipeline import run_text_pipeline
from meisol.simulator import OrderStatus, SimulatedOrderStore


def test_parse_intent_payload_validates_strictly() -> None:
    action = parse_intent_payload(
        {
            "action": "cancel_order",
            "polarity": "negated",
            "identifier": "B17",
            "amount_inr": None,
            "quantity": None,
        }
    )
    assert action.action == "cancel_order"
    assert action.polarity == Polarity.NEGATED
    assert action.simulated is True

    with pytest.raises(ValueError):
        parse_intent_payload({"action": ""})
    with pytest.raises(ValueError):
        parse_intent_payload({"action": "transfer_money", "amount_inr": True})
    with pytest.raises(ValueError):
        parse_intent_payload({"action": "transfer_money", "amount_inr": "NaN"})


def test_text_pipeline_generates_prompt_without_authorizing() -> None:
    store = SimulatedOrderStore()
    proposed = ProposedAction(action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17")
    result = run_text_pipeline(
        "Cancel order B17.",
        proposed_action=proposed,
        store=store,
        session_id="pipe-1",
    )
    assert result.verification.decision == AuthorizationDecision.CLARIFY
    assert result.simulation.state_changed is False
    assert result.confirmation_prompt is not None
    assert "confirm" in result.confirmation_prompt.lower()
    assert store.orders["B17"].status == OrderStatus.ACTIVE


def test_eval_manifest_loads_with_26_cases_and_independent_labels() -> None:
    manifest_path = Path(__file__).resolve().parent.parent / "data" / "eval_manifest_v1.json"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    cases = data["cases"]
    assert len(cases) == 26
    languages = {c["language"] for c in cases}
    assert {"en-IN", "ta-IN", "hi-IN"}.issubset(languages)
    # Only consented local recording should be marked human_recorded.
    human_recorded = [c["case_id"] for c in cases if c["provenance"] == "human_recorded"]
    assert human_recorded == ["en-02"]

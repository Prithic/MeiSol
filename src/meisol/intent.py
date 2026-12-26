"""Reusable structured intent extraction via Sarvam 105B.

LLM output is treated strictly as an *untrusted proposed action* — it NEVER
constitutes human authorization.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from sarvamai import SarvamAI

from meisol.config import SarvamConfig
from meisol.models import Polarity, ProposedAction

INTENT_SYSTEM_PROMPT = (
    "Extract a single proposed user action as a strict JSON object with keys: "
    "action (snake_case string), polarity ('affirmative'|'negated'|'uncertain'), "
    "identifier (string or null), amount_inr (number or null), quantity (number or null). "
    "Return JSON only with no markdown fences or extra text."
)


@dataclass(frozen=True)
class IntentExtractionResult:
    """Result of structured intent extraction."""

    ok: bool
    model: str
    raw_json: dict[str, object]
    proposed_action: ProposedAction
    latency_ms: float


def _parse_optional_decimal(value: object, field_name: str) -> Decimal | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError(f"Field {field_name!r} must not be boolean.")
    try:
        dec = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"Field {field_name!r} is not a valid decimal: {value!r}") from exc
    if not dec.is_finite():
        raise ValueError(f"Field {field_name!r} must be finite.")
    return dec


def parse_intent_payload(payload: dict[str, object]) -> ProposedAction:
    """Strictly validate an LLM JSON payload into a simulated-only ProposedAction."""
    if not isinstance(payload, dict):
        raise ValueError("Intent payload must be a JSON object.")
    action_raw = payload.get("action")
    if not isinstance(action_raw, str) or not action_raw.strip():
        raise ValueError("Intent payload requires a non-empty string 'action'.")

    polarity_raw = str(payload.get("polarity", "uncertain")).strip().lower()
    try:
        polarity = Polarity(polarity_raw)
    except ValueError:
        polarity = Polarity.UNCERTAIN

    identifier_raw = payload.get("identifier")
    if identifier_raw is not None and not isinstance(identifier_raw, str):
        raise ValueError("Field 'identifier' must be a string or null.")
    identifier = identifier_raw.strip() if isinstance(identifier_raw, str) and identifier_raw.strip() else None

    return ProposedAction(
        action=action_raw.strip(),
        polarity=polarity,
        identifier=identifier,
        amount_inr=_parse_optional_decimal(payload.get("amount_inr"), "amount_inr"),
        quantity=_parse_optional_decimal(payload.get("quantity"), "quantity"),
        simulated=True,
    )


def extract_intent(
    text: str,
    config: SarvamConfig,
) -> IntentExtractionResult:
    """Call Sarvam 105B with bounded timeout and return a validated proposed action."""
    if not text or not text.strip():
        raise ValueError("Input text must not be empty for intent extraction.")

    client = SarvamAI(
        api_subscription_key=config.api_key,
        timeout=config.timeout_seconds,
    )

    start = time.perf_counter()
    response = client.chat.completions(
        model=config.llm_model,
        messages=[
            {"role": "system", "content": INTENT_SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
        temperature=0.0,
        max_tokens=200,
        response_format={"type": "json_object"},
        request_options={"timeout_in_seconds": int(config.timeout_seconds)},
    )
    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

    raw_content = response.choices[0].message.content
    parsed = json.loads(raw_content)
    proposed = parse_intent_payload(parsed)

    return IntentExtractionResult(
        ok=True,
        model=config.llm_model,
        raw_json=parsed,
        proposed_action=proposed,
        latency_ms=latency_ms,
    )

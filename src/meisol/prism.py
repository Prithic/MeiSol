"""Advisory ambiguity assessment via Sarvam Prism (`sarvam-prism`).

Prism scores utterance ambiguity as an *advisory signal only*. It NEVER
overrides deterministic semantic contracts, Document AI PO constraints, or
explicit session-bound human authorization.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from sarvamai import SarvamAI

from meisol.config import SarvamConfig

PRISM_MODEL = "sarvam-prism"


@dataclass(frozen=True)
class PrismAssessmentResult:
    ok: bool
    model: str
    raw_response: dict[str, object]
    latency_ms: float
    note: str = "Advisory ambiguity signal only; never overrides deterministic policy or human authorization."


def assess_ambiguity(
    transcript: str,
    config: SarvamConfig,
    *,
    model: str = PRISM_MODEL,
) -> PrismAssessmentResult:
    """Query Sarvam Prism via `client.decisions.create` for advisory ambiguity scoring."""
    if not transcript or not transcript.strip():
        raise ValueError("Transcript must not be empty.")

    client = SarvamAI(
        api_subscription_key=config.api_key,
        timeout=config.timeout_seconds,
    )
    start = time.perf_counter()
    response = client.decisions.create(
        model=model,
        state=transcript.strip(),
        questions={
            "is_ambiguous": {
                "type": "noul",
                "instructions": (
                    "Is this order instruction ambiguous, contradictory, or missing "
                    "a single clear order ID, quantity, or affirmative/negative intent?"
                ),
            }
        },
        request_options={"timeout_in_seconds": int(config.timeout_seconds)},
    )
    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
    raw = response.model_dump() if hasattr(response, "model_dump") else {"raw": str(response)}
    return PrismAssessmentResult(
        ok=True,
        model=model,
        raw_response=raw,
        latency_ms=latency_ms,
    )

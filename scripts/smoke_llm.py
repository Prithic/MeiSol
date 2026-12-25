#!/usr/bin/env python3
"""Authenticated smoke test for Sarvam 105B structured intent extraction.

Takes a transcript (for example from `scripts/smoke_saaras.py`), asks
`sarvam-105b` for a JSON proposed action, and checks it deterministically with
`meisol.verify_action()`. All actions are simulated only.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from decimal import Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from sarvamai import SarvamAI  # noqa: E402

from meisol.config import SarvamConfig  # noqa: E402
from meisol.contracts import verify_action  # noqa: E402
from meisol.models import Polarity, ProposedAction  # noqa: E402

SYSTEM_PROMPT = (
    "Extract a single proposed user action as a strict JSON object with keys: "
    "action (snake_case string), polarity ('affirmative'|'negated'|'uncertain'), "
    "identifier (string or null), amount_inr (number or null), quantity (number or null). "
    "Return JSON only with no markdown fences or extra text."
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a live Sarvam 105B structured intent extraction smoke test."
    )
    parser.add_argument(
        "--text",
        required=True,
        help="Input transcript text to extract a structured proposed action from.",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Override SARVAM_LLM_MODEL (default: sarvam-105b).",
    )
    return parser.parse_args()


def _parse_decimal(value: object) -> Decimal | None:
    if value is None or value == "":
        return None
    return Decimal(str(value))


def main() -> int:
    args = parse_args()
    try:
        config = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
    except (RuntimeError, ValueError) as exc:
        print(f"CONFIG_ERROR: {exc}", file=sys.stderr)
        return 2

    model = args.model or config.llm_model
    client = SarvamAI(
        api_subscription_key=config.api_key,
        timeout=config.timeout_seconds,
    )

    start = time.perf_counter()
    try:
        response = client.chat.completions(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": args.text},
            ],
            temperature=0.0,
            max_tokens=200,
            response_format={"type": "json_object"},
            request_options={"timeout_in_seconds": int(config.timeout_seconds)},
        )
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        print(
            json.dumps(
                {
                    "ok": False,
                    "source": "live_api",
                    "model": model,
                    "latency_ms": latency_ms,
                    "error_type": type(exc).__name__,
                    "status_code": getattr(exc, "status_code", None),
                    "error_message": str(exc),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1

    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
    raw_content = response.choices[0].message.content
    extracted = json.loads(raw_content)

    polarity_raw = str(extracted.get("polarity", "uncertain")).lower()
    try:
        polarity = Polarity(polarity_raw)
    except ValueError:
        polarity = Polarity.UNCERTAIN

    proposed = ProposedAction(
        action=str(extracted.get("action") or "unknown"),
        polarity=polarity,
        identifier=extracted.get("identifier"),
        amount_inr=_parse_decimal(extracted.get("amount_inr")),
        quantity=_parse_decimal(extracted.get("quantity")),
        simulated=True,
    )
    verification = verify_action(args.text, proposed)

    print(
        json.dumps(
            {
                "ok": True,
                "source": "live_api",
                "model": model,
                "latency_ms": latency_ms,
                "input_text": args.text,
                "extracted_intent": extracted,
                "verification_decision": verification.decision.value,
                "verification_findings": [
                    {
                        "rule": f.rule,
                        "status": f.status.value,
                        "message": f.message,
                    }
                    for f in verification.findings
                ],
                "simulated_only": verification.simulated_only,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

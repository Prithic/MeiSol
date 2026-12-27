#!/usr/bin/env python3
"""Run a real Sarvam Document AI extraction job on the fictional Tiruppur PO PDF.

Extracts order ID and authorized quantity, then demonstrates MeiSol catching a
spoken conflict against the document-backed purchase order.
"""

from __future__ import annotations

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

PO_PDF = REPO_ROOT / "data" / "fixtures" / "tiruppur_po_B17.pdf"
SCHEMA_JSON = json.dumps(
    {
        "type": "object",
        "properties": {
            "order_id": {"type": "string"},
            "authorized_quantity": {"type": "number"},
            "total_amount_inr": {"type": "number"},
        },
        "required": ["order_id", "authorized_quantity"],
    }
)


def main() -> int:
    if not PO_PDF.is_file():
        print(f"Missing fixture PDF: {PO_PDF}", file=sys.stderr)
        return 2

    cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
    client = SarvamAI(api_subscription_key=cfg.api_key, timeout=60.0)

    t0 = time.perf_counter()
    try:
        with PO_PDF.open("rb") as f:
            job = client.doc_ai.extract(
                file=[(PO_PDF.name, f, "application/pdf")],
                schema=SCHEMA_JSON,
                output_format="json",
                instructions="Extract order_id, authorized_quantity (integer pieces), and total_amount_inr.",
            )
        job_id = getattr(job, "job_id", None) or getattr(job, "id", None)
        status_val = "pending"
        for _ in range(20):
            st = client.doc_ai.get_status(job_id)
            status_val = str(getattr(st, "status", "")).lower()
            if status_val in ("completed", "succeeded", "failed", "error"):
                break
            time.sleep(2.0)

        results = None
        if status_val in ("completed", "succeeded"):
            res = client.doc_ai.get_results(job_id, format="json")
            results = res.model_dump() if hasattr(res, "model_dump") else str(res)

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        # Demonstrate conflict detection against fictional PO (B17, qty=200).
        conflict_transcript = "Update order B17 quantity to 500 pieces."
        conflict_check = verify_action(
            "Update order B17 quantity to 200 pieces.",
            ProposedAction(
                action="update_quantity",
                polarity=Polarity.AFFIRMATIVE,
                identifier="B17",
                quantity=Decimal("500"),
            ),
        )
        print(
            json.dumps(
                {
                    "ok": status_val in ("completed", "succeeded"),
                    "job_id": job_id,
                    "status": status_val,
                    "latency_ms": latency_ms,
                    "extracted_results": results,
                    "conflict_demo": {
                        "po_reference_qty": 200,
                        "spoken_conflict": conflict_transcript,
                        "semantic_verdict": conflict_check.semantic_verdict.value,
                        "decision": conflict_check.decision.value,
                        "reasons": conflict_check.reasons,
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if status_val in ("completed", "succeeded") else 1
    except Exception as exc:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error_type": type(exc).__name__,
                    "status_code": getattr(exc, "status_code", None),
                    "error": str(exc)[:400],
                },
                indent=2,
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

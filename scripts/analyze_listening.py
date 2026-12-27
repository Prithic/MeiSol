#!/usr/bin/env python3
"""Score anonymous participant listening responses against private operator key.

Usage:
    python scripts/analyze_listening.py \
      --key reports/private/preview_study/delivery_ta/arm_0_xxxx/key.json \
      --responses responses-1.json responses-2.json
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path


def _extract_id(text: str) -> str:
    m = re.search(r"\b([A-Za-z]{1,4})[-\s]?(\d{1,6})\b", text)
    return f"{m.group(1).upper()}{m.group(2)}" if m else ""


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze blinded listening responses.")
    parser.add_argument("--key", required=True, type=Path, help="Operator key.json path.")
    parser.add_argument("--responses", nargs="+", required=True, type=Path, help="Anonymous response JSON files.")
    args = parser.parse_args()

    key = json.loads(args.key.read_text(encoding="utf-8"))
    by_style: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))

    for resp_path in args.responses:
        data = json.loads(resp_path.read_text(encoding="utf-8"))
        for row in data.get("answers", []):
            meta = key.get(row.get("clip", ""))
            if not meta:
                continue
            style = meta["style"]
            expected_approve = meta["expected_approve"]
            decision = str(row.get("decision", "")).lower()
            correct = (expected_approve and decision == "approve") or (
                not expected_approve and decision == "reject"
            )
            heard_id = _extract_id(str(row.get("identifier", "")))
            script_id = _extract_id(str(meta.get("spoken_script", "")))
            by_style[style]["decision_correct"].append(1 if correct else 0)
            by_style[style]["id_correct"].append(1 if (heard_id and heard_id == script_id) else 0)
            if row.get("decision_ms") is not None:
                by_style[style]["decision_ms"].append(float(row["decision_ms"]))
            if row.get("confidence") is not None:
                by_style[style]["confidence"].append(float(row["confidence"]))
            if row.get("clarity") is not None:
                by_style[style]["clarity"].append(float(row["clarity"]))

    summary = {}
    for style, metrics in by_style.items():
        n = len(metrics["decision_correct"])
        summary[style] = {
            "n_responses": n,
            "decision_accuracy": round(sum(metrics["decision_correct"]) / n, 3) if n else None,
            "order_id_accuracy": round(sum(metrics["id_correct"]) / n, 3) if n else None,
            "median_decision_ms": round(statistics.median(metrics["decision_ms"]), 1) if metrics["decision_ms"] else None,
            "mean_confidence": round(statistics.mean(metrics["confidence"]), 2) if metrics["confidence"] else None,
            "mean_clarity": round(statistics.mean(metrics["clarity"]), 2) if metrics["clarity"] else None,
        }

    print(json.dumps({"responses_loaded": len(args.responses), "by_style": summary}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

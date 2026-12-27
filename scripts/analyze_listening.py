#!/usr/bin/env python3
"""Score anonymous participant listening responses across ONE OR BOTH counterbalanced arms.

Usage:
    python scripts/analyze_listening.py \
      --keys reports/private/preview_study/delivery_ta/arm_0_xxxx/key.json \
             reports/private/preview_study/delivery_ta/arm_1_yyyy/key.json \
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


def _load_merged_keys(key_paths: list[Path]) -> dict[str, dict]:
    merged: dict[str, dict] = {}
    for kp in key_paths:
        data = json.loads(kp.read_text(encoding="utf-8"))
        for clip_name, meta in data.items():
            if clip_name in merged:
                raise ValueError(f"Duplicate clip key {clip_name!r} across arm key files.")
            merged[clip_name] = meta
    return merged


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze blinded listening responses across arms.")
    parser.add_argument("--keys", "--key", dest="keys", nargs="+", required=True, type=Path, help="Operator key.json file(s).")
    parser.add_argument("--responses", nargs="+", required=True, type=Path, help="Anonymous response JSON files.")
    args = parser.parse_args()

    key = _load_merged_keys(args.keys)
    by_style: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    unmatched_clips = 0

    for resp_path in args.responses:
        data = json.loads(resp_path.read_text(encoding="utf-8"))
        for row in data.get("answers", []):
            meta = key.get(row.get("clip", ""))
            if not meta:
                unmatched_clips += 1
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

    print(
        json.dumps(
            {
                "arms_loaded": len(args.keys),
                "responses_loaded": len(args.responses),
                "unmatched_clips": unmatched_clips,
                "by_style": summary,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

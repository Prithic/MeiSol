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
    m = re.search(r"\b([A-Za-z]{1,4})-?(\d{1,6})\b", text)
    return f"{m.group(1).upper()}{m.group(2)}" if m else ""


def _load_merged_keys(key_paths: list[Path]) -> dict[str, dict]:
    merged: dict[str, dict] = {}
    for arm, kp in enumerate(key_paths):
        data = json.loads(kp.read_text(encoding="utf-8"))
        for clip_name, meta in data.items():
            if clip_name in merged:
                raise ValueError(f"Duplicate clip key {clip_name!r} across arm key files.")
            merged[clip_name] = dict(meta, arm=arm, arm_size=len(data))
    return merged


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze blinded listening responses across arms.")
    parser.add_argument("--keys", "--key", dest="keys", nargs="+", required=True, type=Path, help="Operator key.json file(s).")
    parser.add_argument("--responses", nargs="+", required=True, type=Path, help="Anonymous response JSON files.")
    args = parser.parse_args()

    key = _load_merged_keys(args.keys)
    by_style: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    import math
    participants = []
    invalid = unmatched_clips = excluded = 0
    seen_files = set()
    for resp_path in args.responses:
        try:
            data = json.loads(resp_path.read_text(encoding="utf-8"))
            if not isinstance(data,dict) or data.get("consent") is not True or not isinstance(data.get("answers"),list):
                raise ValueError
            fingerprint = json.dumps(data,sort_keys=True)
            if fingerprint in seen_files:
                raise ValueError
            seen_files.add(fingerprint)
        except (ValueError,OSError):
            excluded += 1
            continue
        arms = {key[row["clip"]]["arm"] for row in data["answers"]
                if isinstance(row, dict) and isinstance(row.get("clip"), str) and row["clip"] in key}
        if len(arms) > 1:
            excluded += 1
            continue
        seen = set()
        answers = []
        for row in data["answers"]:
            clip = str(row.get("clip","")) if isinstance(row,dict) else ""
            meta = key.get(clip)
            if not meta:
                unmatched_clips += 1
                continue
            decision = str(row.get("decision","")).lower()
            try:
                values = [float(row[k]) for k in ("decision_ms","confidence","clarity")]
                if (clip in seen or decision not in ("approve","reject","unsure")
                        or not all(map(math.isfinite,values)) or values[0] <= 0
                        or any(x not in range(1,6) for x in values[1:])
                        or not all(isinstance(row.get(k),str) and row[k].strip() for k in ("identifier","quantity","meaning"))):
                    raise ValueError
            except (ValueError,TypeError,KeyError):
                invalid += 1
                continue
            seen.add(clip)
            script = meta["spoken_script"]
            correct = decision == ("approve" if meta["expected_approve"] else "reject")
            script_id = _extract_id(script)
            nums = re.findall(r"(?<![A-Za-z0-9])\d+",script)
            scores = dict(decision_correct=int(correct),
                          id_correct=int(bool(script_id) and _extract_id(row["identifier"]) == script_id),
                          decision_ms=values[0], confidence=values[1], clarity=values[2])
            if nums:
                scores["quantity_correct"] = int(re.findall(r"\d+",row["quantity"]) == nums)
            for marker,pattern in (("warning",r"warning|எச்சரிக்கை"),("negation",r"வேண்டாம்|பண்ணாத|do not|don't|hold")):
                if re.search(pattern,script,re.I):
                    scores[marker+"_decision"] = int(correct)
            for metric,value in scores.items():
                by_style[meta["style"]][metric].append(value)
            answers.append(scores)
        if not seen:
            excluded += 1
            continue
        arm = key[next(iter(seen))]
        participants.append(dict(arm=arm["arm"], valid=len(answers),missing=arm["arm_size"]-len(answers),
                                 quantity_correct=sum(x.get("quantity_correct",0) for x in answers),
                                 quantity_n=sum("quantity_correct" in x for x in answers),
                                 correct=sum(x["decision_correct"] for x in answers),
                                 id_correct=sum(x["id_correct"] for x in answers)))
    summary = {}
    for style, metrics in by_style.items():
        n = len(metrics["decision_correct"])
        summary[style] = {
            "n_responses": n,
            "field_counts": {k:{"correct":sum(metrics[k]),"n":len(metrics[k])}
                             for k in ("quantity_correct","warning_decision","negation_decision")},
            "decision_accuracy": round(sum(metrics["decision_correct"]) / n, 3) if n else None,
            "order_id_accuracy": round(sum(metrics["id_correct"]) / n, 3) if n else None,
            "median_decision_ms": round(statistics.median(metrics["decision_ms"]), 1) if metrics["decision_ms"] else None,
            "mean_confidence": round(statistics.mean(metrics["confidence"]), 2) if metrics["confidence"] else None,
            "mean_clarity": round(statistics.mean(metrics["clarity"]), 2) if metrics["clarity"] else None,
        }

    print(
        json.dumps(
            {
                "listener_files_included": len(participants), "valid_trials": sum(x["valid"] for x in participants),
                "participants":participants, "invalid_rows":invalid, "excluded_files":excluded,
                "limitations":"One file per participant assumed. Decision by scenario is a proxy. Blindly grade free-text meaning separately. Time includes playback, replays, reporting and task review. Temperature conditions do not establish expressiveness.",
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

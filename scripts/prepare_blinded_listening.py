#!/usr/bin/env python3
"""Create a blinded human-listening sheet from `reports/private/preview_study/`.

Shuffles A/B order per pair so the listener does not know which clip is
public `bulbul:v3` and which is Sarvam's latest TTS model. All files and the
unblinding key stay strictly inside git-ignored `reports/private/preview_study/`.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

STUDY_DIR = Path(__file__).resolve().parent.parent / "reports" / "private" / "preview_study"
SHEET_PATH = STUDY_DIR / "blinded_listening_sheet.json"
KEY_PATH = STUDY_DIR / "blinded_unblinding_key_PRIVATE.json"


def main() -> int:
    if not STUDY_DIR.is_dir():
        print(f"No study directory found at {STUDY_DIR}. Run scripts/run_preview_tts_study.py first.")
        return 2

    public_files = sorted(STUDY_DIR.glob("*_public.wav"))
    if not public_files:
        print("No paired WAV clips found.")
        return 2

    import shutil
    import secrets
    rng = random.SystemRandom()
    run = STUDY_DIR / secrets.token_hex(8)
    participant = run / "participant"
    participant.mkdir(parents=True)
    sheet_items: list[dict[str, object]] = []
    key_map: dict[str, dict[str, str]] = {}

    for pub in public_files:
        case_id = pub.name.removesuffix("_public.wav")
        prv = STUDY_DIR / f"{case_id}_preview.wav"
        if not prv.is_file():
            continue
        pair = [("public_bulbul_v3", pub.name), ("latest_tts_model", prv.name)]
        rng.shuffle(pair)
        case_id = secrets.token_hex(5)
        for label, (_, filename) in zip("AB", pair):
            shutil.copyfile(STUDY_DIR / filename, participant / f"{case_id}_{label}.wav")
        key_map[case_id] = {"A": pair[0][0], "B": pair[1][0]}
        sheet_items.append(
            {
                "case_id": case_id,
                "clip_A": f"{case_id}_A.wav",
                "clip_B": f"{case_id}_B.wav",
                "score_A_clarity_1_to_5": None,
                "score_B_clarity_1_to_5": None,
                "heard_order_id_correctly_A": None,
                "heard_order_id_correctly_B": None,
                "heard_negation_correctly_A": None,
                "heard_negation_correctly_B": None,
                "preferred_clip": None,
            }
        )

    rng.shuffle(sheet_items)
    (participant / SHEET_PATH.name).write_text(json.dumps({"instructions": "Rate clips A/B before opening the unblinding key.", "pairs": sheet_items}, indent=2), encoding="utf-8")
    (run / KEY_PATH.name).write_text(json.dumps(key_map, indent=2), encoding="utf-8")
    print(f"Created blinded listening sheet ({len(sheet_items)} pairs) inside git-ignored {participant}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

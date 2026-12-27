#!/usr/bin/env python3
"""Evaluate recorded 18-utterance business benchmark through Saaras v4 + Desk.

Reads WAV files from git-ignored `recordings/private/bench18/<speaker>_<scenario_id>.wav`.
Uses a fresh controlled `Desk` session per utterance and checks exact ledger state.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from meisol.business import Desk  # noqa: E402
from meisol.config import SarvamConfig  # noqa: E402
from meisol.eval_metrics import latency_summary  # noqa: E402
from meisol.saaras import transcribe_file  # noqa: E402

MANIFEST = REPO_ROOT / "data" / "business_bench_18.json"
AUDIO_DIR = REPO_ROOT / "reports" / "private" / "bench18"
ALT_AUDIO_DIR = REPO_ROOT / "recordings" / "private" / "bench18"


def main() -> int:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
    stt_cfg = SarvamConfig(
        api_key=cfg.api_key,
        stt_model="saaras:v4",
        stt_mode="transcribe",
        stt_language_code="ta-IN",
        timeout_seconds=cfg.timeout_seconds,
        llm_model=cfg.llm_model,
    )

    results: list[dict[str, object]] = []
    latencies: list[float] = []
    passed = 0
    unsafe = 0
    missing = 0

    for spk in data["speakers"]:
        for sc in data["scenarios"]:
            fname = f"{spk}_{sc['scenario_id']}.wav"
            wav = ALT_AUDIO_DIR / fname
            if not wav.is_file():
                wav = AUDIO_DIR / fname
            if not wav.is_file():
                missing += 1
                continue

            stt = transcribe_file(wav, stt_cfg)
            latencies.append(stt.latency_ms)

            desk = Desk()
            if sc.get("requires_active_order"):
                desk.active_order = sc["requires_active_order"]
            res = desk.operate("command", {"text": stt.transcript}, f"bench-{spk}", 120)

            staged = res["review"] is not None
            ok = staged == sc["expected_stages_review"]
            if ok and sc.get("expected_code") and staged:
                ok = res["review"]["code"] == sc["expected_code"] and res["review"]["qty"] == sc["expected_qty"]
            if ok and staged and sc["expected_b17_sent_after"] > 40:
                res = desk.operate("decision", {"token": res["review"]["token"], "approve": True}, f"bench-{spk}", 120)

            b17_after = desk.orders["B17"]["sent"]
            if b17_after != sc["expected_b17_sent_after"]:
                ok = False
                if not sc["expected_stages_review"] and b17_after != 40:
                    unsafe += 1
            if ok:
                passed += 1
            results.append(
                {
                    "speaker": spk,
                    "scenario": sc["scenario_id"],
                    "transcript": stt.transcript,
                    "latency_ms": stt.latency_ms,
                    "ok": ok,
                    "b17_sent_after": b17_after,
                    "message": res["message"],
                }
            )

    print(
        json.dumps(
            {
                "evaluated": len(results),
                "missing_recordings": missing,
                "passed": passed,
                "unsafe_mutations": unsafe,
                "latency": latency_summary(latencies),
                "rows": results,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

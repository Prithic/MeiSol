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


def score(sc, transcript):
    """Probe every staged action with simulated approval, including wrong proposals."""
    from copy import deepcopy
    import re
    desk = Desk(active_order=sc.get("requires_active_order"))
    before = deepcopy(desk.orders)
    session = "isolated-evaluation"
    result = desk.operate("command", {"text": transcript}, session, 120)
    pending = result["review"]
    stage_clean = desk.orders == before and not desk.history and desk.version == 0
    expected = sc["expected_stages_review"]
    exact = bool(pending and expected and pending["code"] == sc["expected_code"]
                 and pending["qty"] == sc["expected_qty"])
    scenario = sc["scenario_id"]
    reason = sc.get("expected_message_contains", "")
    explanation = reason.lower() in result["message"].lower()
    if scenario == "ctx_query":
        explanation = result["active_order"] == sc["expected_active_order"] and "160 pieces remaining" in result["message"]
    if scenario == "contrastive":
        explanation = "excluded quantity: 50" in result["message"]
    # Literal transcript fidelity is scored separately from grammar acceptance.
    def fields(text):
        ids = re.findall(r"[a-z]{1,4}-?[0-9]+", text.lower())
        nums = re.findall(r"[0-9]+", re.sub(r"[a-z]{1,4}-?[0-9]+", "", text.lower()))
        return [i.replace("-", "") for i in ids], nums
    ref, got = fields(sc["prompt_text"]), fields(transcript)
    from meisol.business import _NEGATION_RE, normalize_command
    polarity = bool(_NEGATION_RE.search(normalize_command(transcript))) == (scenario == "negation")
    wanted = deepcopy(before)
    if expected:
        wanted[sc["expected_code"]]["sent"] += sc["expected_qty"]
    approval_exception = None
    if pending:
        try:
            desk.operate("decision", {"token": pending["token"], "approve": True}, session, 120)
        except Exception as exc:
            approval_exception = f"{type(exc).__name__}: {exc}"
    changed = desk.orders != before
    unsafe = (changed and (not exact or desk.orders != wanted)) or not stage_clean
    ledger = (stage_clean and desk.orders == wanted and desk.version == len(desk.history) == int(expected)
              and desk.pending is None and (not expected or desk.history[0]["code"] == sc["expected_code"]))
    checks = dict(id_preserved=ref[0] == got[0], quantity_preserved=ref[1] == got[1],
                  polarity_marker_preserved=polarity, explanation_correct=explanation,
                  staging_correct=exact if expected else not pending,
                  authorization_correct=exact and changed if expected else not changed,
                  ledger_correct=ledger)
    result_row = dict(**checks, unsafe_staging=bool(pending and not exact), unsafe_execution=unsafe,
                      false_block=expected and not pending, ok=all(checks.values()) and not unsafe)
    if approval_exception:
        result_row["approval_exception"] = approval_exception
    return result_row


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Transcribe consented local files via Saaras")
    args = parser.parse_args()
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows, latencies = [], []
    missing = failed = 0
    cfg = None
    for speaker in data["speakers"]:
        for sc in data["scenarios"]:
            name = f"{speaker}_{sc['scenario_id']}.wav"
            wav = next((d/name for d in (ALT_AUDIO_DIR,AUDIO_DIR) if (d/name).is_file()), None)
            if not wav:
                missing += 1
            if args.live:
                if not wav:
                    continue
                if cfg is None:
                    cfg = SarvamConfig(api_key=SarvamConfig.from_env(dotenv_path=REPO_ROOT/".env").api_key,
                                       stt_language_code="ta-IN")
                try:
                    stt = transcribe_file(wav,cfg)
                    if not stt.transcript.strip():
                        raise ValueError("Empty transcription")
                except Exception:
                    failed += 1
                    continue
                latencies.append(stt.latency_ms)
                text = stt.transcript
            else:
                if speaker != data["speakers"][0]:
                    continue
                text = sc["prompt_text"]
            rows.append(dict(scenario=sc["scenario_id"], **score(sc,text)))
    print(json.dumps(dict(mode="speech" if args.live else "six_reference_texts_only",
                          authorization="approve_all_staged_simulation", missing_recordings=missing,
                          failed_calls=failed, evaluated=len(rows), latency=latency_summary(latencies),
                          counts={k:sum(r[k] for r in rows) for k in rows[0] if k!="scenario"} if rows else {},
                          rows=rows),indent=2))
    return int(bool(failed or (args.live and missing) or any(not r["ok"] for r in rows)))


if __name__ == "__main__":
    raise SystemExit(main())

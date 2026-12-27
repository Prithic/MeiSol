#!/usr/bin/env python3
"""Paired spoken-receipt study: public Bulbul v3 vs Sarvam's latest TTS model.

CONFIDENTIALITY:
- Reads all preview configuration strictly from ignored `local.env`.
- Never prints or writes confidential model names, endpoints, speaker IDs, or keys.
- Writes generated audio strictly inside git-ignored `reports/private/preview_study/`.
- Outputs ONLY sanitized aggregate findings referencing "Sarvam's latest TTS model".
"""

from __future__ import annotations

import base64
import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from sarvamai import SarvamAI  # noqa: E402
from sarvamai.environment import SarvamAIEnvironment  # noqa: E402

from meisol.config import PreviewTtsConfig, SarvamConfig  # noqa: E402
from meisol.saaras import transcribe_file  # noqa: E402
from meisol.tts import PUBLIC_TTS_MODEL, detect_audio_format  # noqa: E402

STUDY_DIR = REPO_ROOT / "reports" / "private" / "preview_study"

# 10 paired cases across 5 languages covering ID (B17), quantity (15 vs 50), and negation.
CASES: list[dict[str, object]] = [
    {"id": "en_neg_id", "lang": "en-IN", "focus": "negation+id", "text": "Please do not cancel order B17.", "check_tokens": ["17"], "expect_neg": True},
    {"id": "en_qty_warn", "lang": "en-IN", "focus": "quantity", "text": "Warning: update quantity to 15, not 50, for order B17.", "check_tokens": ["15", "50", "17"], "expect_neg": True},
    {"id": "ta_neg_id", "lang": "ta-IN", "focus": "negation+id", "text": "B17 order-அ cancel பண்ணாதீங்க.", "check_tokens": ["17"], "expect_neg": True},
    {"id": "ta_qty_warn", "lang": "ta-IN", "focus": "quantity", "text": "Order B17 quantity 15, 50 இல்லை.", "check_tokens": ["15", "50", "17"], "expect_neg": True},
    {"id": "hi_neg_id", "lang": "hi-IN", "focus": "negation+id", "text": "Please B17 का order cancel मत कीजिए।", "check_tokens": ["17"], "expect_neg": True},
    {"id": "hi_qty_warn", "lang": "hi-IN", "focus": "quantity", "text": "Order B17 की quantity 15 रखिए, 50 नहीं।", "check_tokens": ["15", "50", "17"], "expect_neg": True},
    {"id": "te_neg_id", "lang": "te-IN", "focus": "negation+id", "text": "దయచేసి B17 order cancel చేయకండి.", "check_tokens": ["17"], "expect_neg": True},
    {"id": "te_qty_warn", "lang": "te-IN", "focus": "quantity", "text": "Order B17 quantity 15 మాత్రమే, 50 కాదు.", "check_tokens": ["15", "50", "17"], "expect_neg": True},
    {"id": "kn_neg_id", "lang": "kn-IN", "focus": "negation+id", "text": "ದಯವಿಟ್ಟು B17 order cancel ಮಾಡಬೇಡಿ.", "check_tokens": ["17"], "expect_neg": True},
    {"id": "kn_qty_warn", "lang": "kn-IN", "focus": "quantity", "text": "Order B17 quantity 15 ಇಡಿ, 50 ಬೇಡ.", "check_tokens": ["15", "50", "17"], "expect_neg": True},
]


def _build_preview_client(pcfg: PreviewTtsConfig) -> SarvamAI:
    kwargs: dict[str, object] = {
        "api_subscription_key": pcfg.api_key,
        "timeout": pcfg.timeout_seconds,
    }
    if pcfg.endpoint:
        base_url = pcfg.endpoint.rstrip("/")
        kwargs["environment"] = SarvamAIEnvironment(
            base=base_url,
            creative=f"{base_url}/dubbing",
            production=base_url.replace("https://", "wss://").replace("http://", "ws://"),
        )
    return SarvamAI(**kwargs)


def _synth_and_roundtrip(
    client: SarvamAI,
    stt_cfg: SarvamConfig,
    *,
    model: str,
    speaker: str | None,
    case: dict[str, object],
    tag: str,
) -> dict[str, object]:
    out_wav = STUDY_DIR / f"{case['id']}_{tag}.wav"
    kwargs: dict[str, object] = {
        "text": str(case["text"]),
        "language_code": str(case["lang"]),
        "model": model,
        "request_options": {"timeout_in_seconds": 30},
    }
    if speaker:
        kwargs["speaker"] = speaker

    t0 = time.perf_counter()
    try:
        resp = client.text_to_speech.convert(**kwargs)
        tts_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        audios = getattr(resp, "audios", None) or []
        if not audios:
            return {"ok": False, "tts_ms": tts_ms, "warning": "empty_audio_payload"}
        audio_bytes = base64.b64decode(audios[0])
        fmt = detect_audio_format(audio_bytes)
        out_wav.write_bytes(audio_bytes)
    except Exception as exc:
        tts_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": False,
            "tts_ms": tts_ms,
            "error_type": type(exc).__name__,
            "status_code": getattr(exc, "status_code", None),
        }

    # Saaras round-trip field fidelity check
    lang_stt_cfg = SarvamConfig(
        api_key=stt_cfg.api_key,
        stt_model=stt_cfg.stt_model,
        stt_mode="transcribe",
        stt_language_code=str(case["lang"]),
        timeout_seconds=stt_cfg.timeout_seconds,
        llm_model=stt_cfg.llm_model,
    )
    try:
        stt = transcribe_file(out_wav, lang_stt_cfg)
        transcript = stt.transcript
        import re
        digits_preserved = re.findall(r"\d+", transcript) == re.findall(r"\d+", str(case["text"]))
        return {
            "ok": True,
            "tts_ms": tts_ms,
            "format": fmt,
            "bytes": len(audio_bytes),
            "digits_preserved": digits_preserved,
            "saaras_ms": stt.latency_ms,
            "warning": None if fmt == "wav" else f"unexpected_format:{fmt}",
        }
    except Exception as exc:
        return {
            "ok": True,
            "tts_ms": tts_ms,
            "format": fmt,
            "bytes": len(audio_bytes),
            "digits_preserved": None,
            "stt_error_type": type(exc).__name__,
        }


def _aggregate(rows: list[dict[str, object]], label: str) -> dict[str, object]:
    ok_rows = [r for r in rows if r.get("ok")]
    latencies = [float(r["tts_ms"]) for r in ok_rows if "tts_ms" in r]
    fid_rows = [r for r in ok_rows if r.get("digits_preserved") is not None]
    fid_hits = sum(1 for r in fid_rows if r["digits_preserved"])
    warnings = sum(1 for r in ok_rows if r.get("warning"))
    return {
        "model_label": label,
        "cases_attempted": len(rows),
        "cases_succeeded": len(ok_rows),
        "avg_tts_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else None,
        "min_tts_latency_ms": round(min(latencies), 1) if latencies else None,
        "max_tts_latency_ms": round(max(latencies), 1) if latencies else None,
        "wav_format_ok": sum(1 for r in ok_rows if r.get("format") == "wav"),
        "warnings": warnings,
        "roundtrip_digit_fidelity": f"{fid_hits}/{len(fid_rows)}" if fid_rows else "0/0",
    }


def main() -> int:
    STUDY_DIR.mkdir(parents=True, exist_ok=True)
    stt_cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
    pcfg = PreviewTtsConfig.from_env(dotenv_path=REPO_ROOT / ".env")

    public_client = SarvamAI(api_subscription_key=stt_cfg.api_key, timeout=stt_cfg.timeout_seconds)
    preview_client = _build_preview_client(pcfg)

    public_rows: list[dict[str, object]] = []
    preview_rows: list[dict[str, object]] = []
    per_case: list[dict[str, object]] = []

    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--max-calls", type=int, required=True)
    args = parser.parse_args()
    if args.max_calls < len(CASES) * args.repeats * 4:
        parser.error("Insufficient budget for paired synthesis and transcription")
    import secrets
    run = secrets.token_hex(4)
    for index, original in enumerate(CASES * args.repeats):
        trial = index // len(CASES)
        case = dict(original, id=f"{run}_{trial}_{original['id']}")
        pair = [(public_client, PUBLIC_TTS_MODEL, "priya", "public"),
                (preview_client, pcfg.model, pcfg.speaker, "preview")]
        if (index + trial) % 2:
            pair.reverse()
        rows = {tag: _synth_and_roundtrip(client, stt_cfg, model=model,
                    speaker=speaker, case=case, tag=tag)
                for client, model, speaker, tag in pair}
        pub, prv = rows["public"], rows["preview"]
        public_rows.append(pub)
        preview_rows.append(prv)
        per_case.append(
            {
                "id": case["id"],
                "lang": case["lang"],
                "focus": case["focus"],
                "bulbul_v3_ok": pub.get("ok"),
                "bulbul_v3_ms": pub.get("tts_ms"),
                "bulbul_v3_digits_ok": pub.get("digits_preserved"),
                "latest_tts_ok": prv.get("ok"),
                "latest_tts_ms": prv.get("tts_ms"),
                "latest_tts_digits_ok": prv.get("digits_preserved"),
            }
        )

    summary = {
        "study": "paired_spoken_receipt_comparison",
        "provenance": "synthesized_roundtrip_pending_human_review",
        "total_pairs": len(per_case),
        "repeats": args.repeats,
        "aggregate": {
            "bulbul_v3": _aggregate(public_rows, "bulbul:v3"),
            "latest_tts_model": _aggregate(preview_rows, "Sarvam's latest TTS model"),
        },
        "per_case_sanitized": per_case,
        "confidentiality_note": "Private model identifiers, endpoints, speaker IDs, and generated audio are excluded.",
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

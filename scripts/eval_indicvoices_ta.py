#!/usr/bin/env python3
"""Stream 10 fixed-order Tamil clips from `ai4bharat/IndicVoices` and score Saaras v4.

Reads `HF_TOKEN` strictly from environment, ignored `local.env`, or
`~/.cache/huggingface/token`. Never prints token values.
Saves temporary audio strictly inside git-ignored `reports/private/indicvoices_ta/`.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from datasets import Audio, load_dataset  # noqa: E402
from dotenv import dotenv_values  # noqa: E402

from meisol.config import SarvamConfig  # noqa: E402
from meisol.eval_metrics import char_error_rate, latency_summary, word_error_rate  # noqa: E402
from meisol.saaras import transcribe_file  # noqa: E402

TMP_DIR = REPO_ROOT / "reports" / "private" / "indicvoices_ta"
OUT_JSON = REPO_ROOT / "reports" / "indicvoices_ta_10.json"
MAX_SAMPLES = 10


def _resolve_hf_token() -> str | None:
    tok = os.environ.get("HF_TOKEN", "").strip()
    if tok:
        return tok
    local_env = REPO_ROOT / "local.env"
    if local_env.is_file():
        tok = (dotenv_values(local_env).get("HF_TOKEN") or "").strip()
        if tok:
            return tok
    cache = Path.home() / ".cache" / "huggingface" / "token"
    if cache.is_file():
        return cache.read_text(encoding="utf-8").strip() or None
    return None


def main() -> int:
    hf_tok = _resolve_hf_token()
    if not hf_tok:
        print("CONFIG_ERROR: HF_TOKEN not found. Add a read-only HF_TOKEN to ignored local.env or run `hf auth login`.", file=sys.stderr)
        return 2

    cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
    stt_cfg = SarvamConfig(
        api_key=cfg.api_key,
        stt_model="saaras:v4",
        stt_mode="transcribe",
        stt_language_code="ta-IN",
        timeout_seconds=cfg.timeout_seconds,
        llm_model=cfg.llm_model,
    )

    TMP_DIR.mkdir(parents=True, exist_ok=True)
    ds = load_dataset(
        "ai4bharat/IndicVoices",
        "tamil",
        split="valid",
        streaming=True,
        token=hf_tok,
    )
    if "audio_filepath" in getattr(ds, "features", {}):
        ds = ds.cast_column("audio_filepath", Audio(decode=False))
    if "audio" in getattr(ds, "features", {}):
        ds = ds.cast_column("audio", Audio(decode=False))

    rows: list[dict[str, object]] = []
    latencies: list[float] = []
    wers: list[float] = []
    cers: list[float] = []
    failures = 0

    for idx, sample in enumerate(ds):
        if idx >= MAX_SAMPLES:
            break
        audio = sample.get("audio") or sample.get("audio_filepath")
        ref_text = str(sample.get("text") or sample.get("normalized") or "").strip()
        audio_bytes = audio.get("bytes") if isinstance(audio, dict) else None
        src_path = audio.get("path") if isinstance(audio, dict) else None
        ext = Path(src_path).suffix if src_path else ".wav"
        wav_path = TMP_DIR / f"iv_ta_{idx:02d}{ext or '.wav'}"
        try:
            if audio_bytes:
                wav_path.write_bytes(audio_bytes)
            elif src_path and Path(src_path).is_file():
                wav_path.write_bytes(Path(src_path).read_bytes())
            else:
                raise RuntimeError("No raw audio bytes available in streamed row.")
            res = transcribe_file(wav_path, stt_cfg)
            wer = word_error_rate(ref_text, res.transcript)
            cer = char_error_rate(ref_text, res.transcript)
            latencies.append(res.latency_ms)
            wers.append(wer)
            cers.append(cer)
            rows.append(
                {
                    "index": idx,
                    "ok": True,
                    "wer": wer,
                    "cer": cer,
                    "latency_ms": res.latency_ms,
                    "reference": ref_text,
                    "hypothesis": res.transcript,
                }
            )
        except Exception as exc:
            failures += 1
            rows.append({"index": idx, "ok": False, "error_type": type(exc).__name__})

    summary = {
        "dataset": "ai4bharat/IndicVoices",
        "config": "tamil",
        "split": "valid",
        "license": "CC-BY-4.0 (AI4Bharat)",
        "selection_method": "first 10 streamed rows (indices 0..9), fixed order, no cherry-picking",
        "model": "saaras:v4",
        "samples_attempted": len(rows),
        "samples_succeeded": len(rows) - failures,
        "samples_failed": failures,
        "mean_wer": round(sum(wers) / len(wers), 4) if wers else None,
        "mean_cer": round(sum(cers) / len(cers), 4) if cers else None,
        "latency": latency_summary(latencies),
        "note": "Natural Tamil STT baseline ONLY — kept strictly separate from business-command evaluation.",
        "rows": rows,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

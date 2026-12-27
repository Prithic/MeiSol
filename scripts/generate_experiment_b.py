#!/usr/bin/env python3
"""Generate Experiment B: 8 matched neutral vs expressive WAV pairs privately.

CONFIDENTIALITY:
- Reads preview model and speaker strictly from ignored `local.env`.
- Never prints or writes confidential model IDs, endpoints, or speaker names.
- Saves WAV files strictly inside git-ignored `reports/private/preview_study/delivery/`.
- Varies only supported delivery controls (neutral: pace=1.0, temp=0.3;
  expressive: pace=0.92, temp=0.85) with identical model, voice, language, and text.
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

from meisol.config import PreviewTtsConfig  # noqa: E402
from meisol.tts import detect_audio_format  # noqa: E402

DELIVERY_DIR = REPO_ROOT / "reports" / "private" / "preview_study" / "delivery"
SCRIPTS_PATH = DELIVERY_DIR / "scripts.json"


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


def main() -> int:
    if not SCRIPTS_PATH.is_file():
        print("Missing scripts.json; run scripts/listening_form.py first.", file=sys.stderr)
        return 2

    trials = json.loads(SCRIPTS_PATH.read_text(encoding="utf-8"))
    pcfg = PreviewTtsConfig.from_env(dotenv_path=REPO_ROOT / ".env")
    client = _build_preview_client(pcfg)
    DELIVERY_DIR.mkdir(parents=True, exist_ok=True)

    styles = [
        ("neutral", {"pace": 1.0, "temperature": 0.3}),
        ("expressive", {"pace": 0.92, "temperature": 0.85}),
    ]

    ok_count = 0
    fail_count = 0
    latencies: dict[str, list[float]] = {"neutral": [], "expressive": []}
    results: list[dict[str, object]] = []

    for i, (_task, spoken_text, _expected_approve) in enumerate(trials):
        for style_name, controls in styles:
            out_wav = DELIVERY_DIR / f"{i}-{style_name}.wav"
            kwargs: dict[str, object] = {
                "text": spoken_text,
                "language_code": "en-IN",
                "model": pcfg.model,
                "pace": controls["pace"],
                "temperature": controls["temperature"],
                "request_options": {"timeout_in_seconds": 30},
            }
            if pcfg.speaker:
                kwargs["speaker"] = pcfg.speaker
            t0 = time.perf_counter()
            try:
                resp = client.text_to_speech.convert(**kwargs)
                ms = round((time.perf_counter() - t0) * 1000.0, 2)
                audios = getattr(resp, "audios", None) or []
                if not audios:
                    raise RuntimeError("empty_audio")
                data = base64.b64decode(audios[0])
                fmt = detect_audio_format(data)
                out_wav.write_bytes(data)
                ok_count += 1
                latencies[style_name].append(ms)
                results.append({"pair": i, "style": style_name, "ok": True, "format": fmt, "bytes": len(data), "ms": ms})
            except Exception as exc:
                ms = round((time.perf_counter() - t0) * 1000.0, 2)
                fail_count += 1
                results.append({"pair": i, "style": style_name, "ok": False, "error_type": type(exc).__name__, "status_code": getattr(exc, "status_code", None), "ms": ms})

    summary = {
        "experiment": "B_matched_neutral_vs_expressive",
        "model_label": "Sarvam's latest TTS model",
        "pairs": len(trials),
        "clips_succeeded": ok_count,
        "clips_failed": fail_count,
        "neutral_avg_ms": round(sum(latencies["neutral"]) / len(latencies["neutral"]), 1) if latencies["neutral"] else None,
        "expressive_avg_ms": round(sum(latencies["expressive"]) / len(latencies["expressive"]), 1) if latencies["expressive"] else None,
        "results": results,
    }
    print(json.dumps(summary, indent=2))
    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

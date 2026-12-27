#!/usr/bin/env python3
"""Run a live Indian-language validation matrix (synthesized round-trip).

Tests `ta-IN`, `hi-IN`, `te-IN`, `kn-IN`, and `ml-IN` through:
  Mayura (en-IN -> lang) -> Bulbul v3 (lang TTS) -> Saaras v4 (STT)
                         -> Sarvam 105B (intent) -> MeiSol verify_action

Provenance is explicitly marked `synthesized_roundtrip_pending_human_review`.
Synthesized round-trips NEVER replace human native-speaker audio evaluation.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from meisol.config import SarvamConfig  # noqa: E402
from meisol.contracts import verify_action  # noqa: E402
from meisol.intent import extract_intent  # noqa: E402
from meisol.saaras import transcribe_file  # noqa: E402
from meisol.translate import translate_confirmation  # noqa: E402
from meisol.tts import synthesize_confirmation  # noqa: E402

SOURCE_TEXT = "Please do not cancel order B17."
LANGUAGES = ["ta-IN", "hi-IN", "te-IN", "kn-IN", "ml-IN"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run live Indic round-trip matrix.")
    parser.add_argument(
        "--languages",
        default=",".join(LANGUAGES),
        help="Comma-separated BCP-47 language codes.",
    )
    args = parser.parse_args()
    langs = [x.strip() for x in args.languages.split(",") if x.strip()]

    cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
    out_dir = REPO_ROOT / "reports" / "private" / "lang_matrix"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, object]] = []

    for lang in langs:
        entry: dict[str, object] = {
            "language_code": lang,
            "provenance": "synthesized_roundtrip_pending_human_review",
            "ok": False,
        }
        try:
            tr = translate_confirmation(SOURCE_TEXT, cfg, source_language_code="en-IN", target_language_code=lang)
            wav_path = out_dir / f"{lang}.wav"
            tts = synthesize_confirmation(tr.translated_text, cfg, output_path=wav_path, language_code=lang)
            stt_cfg = SarvamConfig(
                api_key=cfg.api_key,
                stt_model=cfg.stt_model,
                stt_mode="transcribe",
                stt_language_code=lang,
                timeout_seconds=cfg.timeout_seconds,
                llm_model=cfg.llm_model,
            )
            stt = transcribe_file(wav_path, stt_cfg)
            intent = extract_intent(stt.transcript, cfg)
            ver = verify_action(stt.transcript, intent.proposed_action)
            entry.update(
                {
                    "ok": True,
                    "translated_text": tr.translated_text,
                    "id_preserved_in_translation": "B17" in tr.preserved_tokens,
                    "mayura_ms": tr.latency_ms,
                    "bulbul_ms": tts.latency_ms,
                    "bulbul_format": tts.detected_format,
                    "saaras_ms": stt.latency_ms,
                    "saaras_transcript": stt.transcript,
                    "llm_ms": intent.latency_ms,
                    "extracted_intent": intent.raw_json,
                    "semantic_verdict": ver.semantic_verdict.value,
                    "authorization_decision": ver.decision.value,
                }
            )
        except Exception as exc:
            entry["error_type"] = type(exc).__name__
            entry["error"] = str(exc)
        rows.append(entry)

    print(json.dumps({"source_text": SOURCE_TEXT, "results": rows}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

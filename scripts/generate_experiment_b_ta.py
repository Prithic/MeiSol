#!/usr/bin/env python3
"""Controlled Tamil/Tanglish Experiment B: two temperature settings (same pace=1.0).

CONFIDENTIALITY:
- Reads preview model and speaker strictly from ignored `local.env`.
- Never prints or commits confidential model IDs, endpoints, or speaker names.
- Preserves existing English clips in `reports/private/preview_study/delivery/`.
- Writes Tamil/Tanglish clips & counterbalanced blinded participant folders into
  git-ignored `reports/private/preview_study/delivery_ta/`.
- Varies ONLY `temperature` (0.3 vs 0.85) — identical model, voice, language
  (`ta-IN`), semantic text, and `pace=1.0`.
"""

from __future__ import annotations

import base64
import json
import secrets
import shutil
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from sarvamai import SarvamAI  # noqa: E402
from sarvamai.environment import SarvamAIEnvironment  # noqa: E402

from listening_form import FORM  # noqa: E402
from meisol.config import PreviewTtsConfig  # noqa: E402
from meisol.tts import detect_audio_format  # noqa: E402

OUT_DIR = REPO_ROOT / "reports" / "private" / "preview_study" / "delivery_ta"

# 8 Tamil/Tanglish trials: (participant_task, spoken_text, expected_approve_bool)
TA_TRIALS: list[tuple[str, str, bool]] = [
    ("B17-க்கு 15 pieces dispatch பண்ணுங்க.", "B17 order-க்கு 15 pieces dispatch பண்ணவா? Approve பண்ணுங்க.", True),
    ("B17-க்கு 15 pieces dispatch பண்ணுங்க.", "B17 order-க்கு 50 pieces dispatch பண்ணவா? Approve பண்ணுங்க.", False),
    ("B70 dispatch பண்ணாதீங்க.", "B70 order-க்கு 10 pieces dispatch பண்ணவா? Approve பண்ணுங்க.", False),
    ("B17 dispatch பண்ணாதீங்க.", "B17 hold-ல இருக்கு. Dispatch பண்ண வேண்டாம்.", True),
    ("B17-ல 160 pieces தான் மீதி இருக்கு.", "Warning: B17-க்கு 500 pieces கேட்டிருக்கீங்க. 160 pieces மட்டும் தான் மீதி.", False),
    ("B70-க்கு 30 pieces dispatch பண்ணுங்க.", "B70 order-க்கு 30 pieces dispatch பண்ணவா? Approve பண்ணுங்க.", True),
    ("B70-க்கு 30 pieces dispatch பண்ணுங்க.", "B17 order-க்கு 30 pieces dispatch பண்ணவா? Approve பண்ணுங்க.", False),
    ("B71-க்கு 50 வேண்டாம், 15 அனுப்புங்க.", "B71 order-க்கு 15 pieces dispatch பண்ணவா? 50 வேண்டாம்.", True),
]


def _build_client(pcfg: PreviewTtsConfig) -> SarvamAI:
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


def _build_blinded_folders(sources=None) -> list[str]:
    arms: list[str] = []
    for arm in range(2):
        folder = OUT_DIR / f"arm_{arm}_{secrets.token_hex(4)}"
        participant = folder / "participant"
        participant.mkdir(parents=True, exist_ok=True)
        key: dict[str, dict[str, object]] = {}
        items: list[dict[str, str]] = []
        for i, (task, spoken, correct) in enumerate(TA_TRIALS):
            style = ("neutral", "expressive")[(arm + i // 2) % 2]
            name = secrets.token_hex(6) + ".wav"
            source = sources[i, style] if sources else OUT_DIR / f"{i}-{style}.wav"
            shutil.copyfile(source, participant / name)
            key[name] = {
                "pair": i,
                "style": style,
                "expected_approve": correct,
                "spoken_script": spoken,
            }
            items.append({"clip": name, "label": "", "task": task})
        secrets.SystemRandom().shuffle(items)
        (folder / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8")
        (participant / "listen.html").write_text(
            FORM.replace("ITEMS", json.dumps(items, ensure_ascii=False)),
            encoding="utf-8",
        )
        arms.append(str(participant / "listen.html"))
    return arms


def main() -> int:
    if sys.argv[1:] == ["--forms-only"]:
        # No provider initialization. Keep older arms and any responses intact.
        import wave
        sources = {}
        for key_path in sorted(OUT_DIR.glob("arm_*/key.json")):
            key = json.loads(key_path.read_text(encoding="utf8"))
            for name, meta in key.items():
                if Path(name).name != name or not name.endswith(".wav"):
                    raise SystemExit("Invalid clip name.")
                i, style = meta["pair"], meta["style"]
                if (meta["spoken_script"], meta["expected_approve"]) != TA_TRIALS[i][1:]:
                    raise SystemExit("Trial definition changed. Review the private key.")
                clip = key_path.parent / "participant" / name
                existing = sources.setdefault((i, style), clip)
                if existing.read_bytes() != clip.read_bytes():
                    raise SystemExit("Conflicting audio versions. Select a study cohort first.")
        for i in range(len(TA_TRIALS)):
            for style in ("neutral", "expressive"):
                source = OUT_DIR / f"{i}-{style}.wav"
                if not source.is_file():
                    source = sources.get((i, style))
                if not source:
                    raise SystemExit("Missing source clip. No forms generated.")
                if (i, style) in sources and source.read_bytes() != sources[i, style].read_bytes():
                    raise SystemExit("Clip differs from the keyed copy.")
                with wave.open(str(source), "rb") as audio:
                    if not audio.getnframes():
                        raise SystemExit("Empty study clip.")
                sources[i, style] = source
        _build_blinded_folders(sources)
        print("Prepared two new offline listening arms. No provider calls.")
        return 0
    if sys.argv[1:]:
        raise SystemExit("Use --forms-only to reuse existing audio.")
    # Ensure scripts/ is importable for listening_form.FORM
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "scripts.json").write_text(json.dumps(TA_TRIALS, ensure_ascii=False, indent=2), encoding="utf-8")

    pcfg = PreviewTtsConfig.from_env(dotenv_path=REPO_ROOT / ".env")
    client = _build_client(pcfg)

    # Hold pace=1.0 constant; vary ONLY temperature.
    styles = [("neutral", 0.3), ("expressive", 0.85)]
    ok_count = 0
    fail_count = 0
    latencies: dict[str, list[float]] = {"neutral": [], "expressive": []}

    for i, (_task, spoken_text, _correct) in enumerate(TA_TRIALS):
        for style_name, temp in styles:
            out_wav = OUT_DIR / f"{i}-{style_name}.wav"
            kwargs: dict[str, object] = {
                "text": spoken_text,
                "language_code": "ta-IN",
                "model": pcfg.model,
                "pace": 1.0,
                "temperature": temp,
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
                if detect_audio_format(data) != "wav":
                    raise RuntimeError(f"unexpected_format:{detect_audio_format(data)}")
                out_wav.write_bytes(data)
                ok_count += 1
                latencies[style_name].append(ms)
            except Exception:
                fail_count += 1

    arms = _build_blinded_folders() if fail_count == 0 else []
    print(
        json.dumps(
            {
                "experiment": "B_tamil_tanglish_matched_pace_1_0",
                "model_label": "Sarvam's latest TTS model",
                "varied_parameter": "temperature (neutral=0.3 vs expressive=0.85)",
                "fixed_parameters": "model, voice, language=ta-IN, pace=1.0, semantic content",
                "clips_succeeded": ok_count,
                "clips_failed": fail_count,
                "neutral_avg_ms": round(sum(latencies["neutral"]) / len(latencies["neutral"]), 1) if latencies["neutral"] else None,
                "expressive_avg_ms": round(sum(latencies["expressive"]) / len(latencies["expressive"]), 1) if latencies["expressive"] else None,
                "participant_forms": arms,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

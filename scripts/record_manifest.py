#!/usr/bin/env python3
"""Interactive consented recording workflow for MeiSol's 26-case evaluation manifest.

Saves all raw audio strictly inside git-ignored `recordings/private/<case_id>.wav`
and records provenance metadata in git-ignored `reports/private/recording_session.json`.
Never modifies reference labels or passes reference labels to runtime inference.
"""

from __future__ import annotations

import argparse
import json
import sys
import wave
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = REPO_ROOT / "data" / "eval_manifest_v1.json"
PRIVATE_RECORDINGS_DIR = REPO_ROOT / "recordings" / "private"
SESSION_LOG_PATH = REPO_ROOT / "reports" / "private" / "recording_session.json"


def _record_wav(out_path: Path, seconds: float, sample_rate: int = 16000) -> int:
    import sounddevice as sd

    frames = int(seconds * sample_rate)
    audio = sd.rec(frames, samplerate=sample_rate, channels=1, dtype="int16")
    sd.wait()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(audio.tobytes())
    return out_path.stat().st_size


def main() -> int:
    parser = argparse.ArgumentParser(description="Interactive manifest recording workflow.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--seconds", type=float, default=4.0)
    parser.add_argument("--language", default=None, help="Filter by BCP-47 language (e.g. en-IN, ta-IN, hi-IN).")
    parser.add_argument("--only-pending", action="store_true", help="Skip cases that already have a WAV file.")
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    cases = manifest["cases"]
    if args.language:
        cases = [c for c in cases if c["language"] == args.language]

    consent = input("Confirm speaker consents to private local recording for evaluation (yes/no): ").strip().lower()
    if consent != "yes":
        print("Recording cancelled (consent not confirmed).")
        return 0

    log_data = {"updated_at": datetime.now(timezone.utc).isoformat(), "recordings": {}}
    if SESSION_LOG_PATH.is_file():
        log_data = json.loads(SESSION_LOG_PATH.read_text(encoding="utf-8"))

    for case in cases:
        case_id = case["case_id"]
        out_path = PRIVATE_RECORDINGS_DIR / f"{case_id}.wav"
        if args.only_pending and out_path.is_file():
            continue
        print(f"\n[{case_id} | {case['language']} | {case['category']}]")
        print(f"Prompt: {case['prompt_text']}")
        cmd = input("Press Enter to record, 's' to skip, 'q' to quit: ").strip().lower()
        if cmd == "q":
            break
        if cmd == "s":
            continue
        print(f"Recording {args.seconds:.1f}s...")
        size_bytes = _record_wav(out_path, args.seconds)
        print(f"Saved {size_bytes} bytes -> {out_path}")
        log_data["recordings"][case_id] = {
            "audio_path": str(out_path.relative_to(REPO_ROOT)),
            "provenance": "human_recorded",
            "consent_confirmed": True,
            "bytes": size_bytes,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
        }
        log_data["updated_at"] = datetime.now(timezone.utc).isoformat()
        SESSION_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        SESSION_LOG_PATH.write_text(json.dumps(log_data, indent=2), encoding="utf-8")

    print(f"\nSession log saved privately to {SESSION_LOG_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Record a short, consented WAV sample locally for Saaras verification.

Saves to `recordings/private/sample.wav` (git-ignored) by default.
Requires `sounddevice` and `numpy` (or use Windows Voice Recorder / ffmpeg).
"""

from __future__ import annotations

import argparse
import sys
import wave
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT / "recordings" / "private" / "sample.wav"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Record a short consented mono 16kHz WAV sample."
    )
    parser.add_argument(
        "--seconds",
        type=float,
        default=4.0,
        help="Recording duration in seconds (default: 4.0, max: 25.0).",
    )
    parser.add_argument(
        "--sample-rate",
        type=int,
        default=16000,
        help="Sample rate in Hz (default: 16000).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
        help="Output WAV path (keep inside git-ignored recordings/private/).",
    )
    parser.add_argument(
        "--prompt",
        default="Don't cancel order B17.",
        help="Reminder phrase to read aloud after recording starts.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.seconds <= 0 or args.seconds > 25:
        print("Duration must be between 0 and 25 seconds.", file=sys.stderr)
        return 2

    try:
        import sounddevice as sd
    except ImportError:
        print(
            "sounddevice is not installed. Record with Windows Sound Recorder or "
            "ffmpeg and save to recordings/private/sample.wav.",
            file=sys.stderr,
        )
        return 2

    print(f"Recording {args.seconds:.1f}s at {args.sample_rate} Hz (mono 16-bit PCM)...")
    print(f"Speak now: \"{args.prompt}\"")
    frames = int(args.seconds * args.sample_rate)
    audio = sd.rec(frames, samplerate=args.sample_rate, channels=1, dtype="int16")
    sd.wait()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(args.out), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(args.sample_rate)
        wf.writeframes(audio.tobytes())

    size_bytes = args.out.stat().st_size
    print(f"Saved {size_bytes} bytes to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

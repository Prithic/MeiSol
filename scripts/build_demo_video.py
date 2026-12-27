#!/usr/bin/env python3
"""Assemble MeiSol Business Day 3 90-second demo video (1920x1080, 30 FPS).

Honesty invariant:
- This script NEVER fabricates live microphone footage.
- Missing genuine screen-recording clips are explicitly reported by --check.
- Output stays strictly local under git-ignored reports/private/demo/.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = REPO_ROOT / "reports" / "private" / "demo"
CLIPS_DIR = DEMO_DIR / "clips"
SRT_PATH = DEMO_DIR / "meisol_day3_demo_90s.srt"
OUTPUT_MP4 = DEMO_DIR / "meisol_day3_demo_90s.mp4"

SEGMENTS: list[tuple[str, int, str, bool]] = [
    ("01_problem", 8, "In Tiruppur textile dispatch desks, one dropped negative or altered order ID can turn a safe voice note into an expensive mistake.", False),
    ("02_workspace", 10, "MeiSol Business puts deterministic semantic contracts, purchase-order limits, and explicit human approval between speech models and your ledger.", False),
    ("03_live_mic_query", 15, "Watch a live Tamil and Tanglish query transcribed by Saaras. MeiSol answers from the verified ledger and locks order B17 as the active context.", True),
    ("04_dispatch_approve", 15, "A contextual follow-up proposes dispatching fifteen pieces. Nothing moves until the operator inspects the Verified Voice Receipt and clicks Approve.", False),
    ("05_block_unsafe", 10, "A Tamil negation or a five-hundred-piece request against a two-hundred-piece PO is blocked immediately, with zero ledger mutation.", False),
    ("06_doc_ai_po", 10, "Purchase-order limits come from Document AI extraction, reviewed before they enforce any business rule.", False),
    ("07_research_evidence", 14, "Behind the desk: seven live public Sarvam integrations, 135 passing tests, an IndicVoices Tamil baseline, and sanitized paired TTS research.", False),
    ("08_closing", 8, "MeiSol Business by Team CODEVERSE. Preserve meaning before machines act.", False),
]


def _fmt_srt_time(seconds: int) -> str:
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d},000"


def write_srt() -> Path:
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    t = 0
    for idx, (_, dur, text, _) in enumerate(SEGMENTS, start=1):
        start = _fmt_srt_time(t)
        t += dur
        end = _fmt_srt_time(t)
        lines.append(f"{idx}\n{start} --> {end}\n{text}\n")
    SRT_PATH.write_text("\n".join(lines), encoding="utf-8")
    return SRT_PATH


def find_clip(stem: str) -> Path | None:
    for ext in (".mp4", ".mov", ".webm", ".mkv", ".png", ".jpg"):
        candidate = CLIPS_DIR / f"{stem}{ext}"
        if candidate.is_file():
            return candidate
    return None


def check_ready() -> tuple[bool, list[str]]:
    missing: list[str] = []
    for stem, dur, _, needs_mic in SEGMENTS:
        clip = find_clip(stem)
        if clip is None:
            tag = " [REQUIRES GENUINE HUMAN MIC RECORDING]" if needs_mic else ""
            missing.append(f"{stem}.mp4 ({dur}s){tag}")
    return len(missing) == 0, missing


def assemble() -> int:
    if not shutil.which("ffmpeg"):
        print("ERROR: ffmpeg not found on PATH.")
        return 1
    ready, missing = check_ready()
    if not ready:
        print("BLOCKED: Missing genuine demo clips under", CLIPS_DIR)
        for m in missing:
            print("  -", m)
        print("Record missing clips first; refusing to fabricate live footage.")
        return 2

    srt = write_srt()
    norm_dir = DEMO_DIR / "_norm"
    norm_dir.mkdir(parents=True, exist_ok=True)
    concat_list = norm_dir / "concat.txt"
    entries: list[str] = []

    for stem, dur, _, _ in SEGMENTS:
        src = find_clip(stem)
        assert src is not None
        out = norm_dir / f"{stem}.mp4"
        vf = "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p"
        if src.suffix.lower() in (".png", ".jpg"):
            cmd = [
                "ffmpeg", "-y", "-loop", "1", "-i", str(src), "-t", str(dur),
                "-vf", vf, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                "-an", str(out),
            ]
        else:
            cmd = [
                "ffmpeg", "-y", "-i", str(src), "-t", str(dur),
                "-vf", vf, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                "-an", str(out),
            ]
        subprocess.run(cmd, check=True)
        entries.append(f"file '{out.as_posix()}'")

    concat_list.write_text("\n".join(entries) + "\n", encoding="utf-8")
    merged = norm_dir / "merged_video.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(merged)],
        check=True,
    )

    narration = DEMO_DIR / "narration.wav"
    cmd_final = ["ffmpeg", "-y", "-i", str(merged)]
    if narration.is_file():
        cmd_final += ["-i", str(narration), "-c:a", "aac", "-b:a", "192k", "-shortest"]
    else:
        cmd_final += ["-an"]

    srt_escaped = srt.as_posix().replace(":", r"\:")
    cmd_final += [
        "-vf", f"subtitles='{srt_escaped}':force_style='FontSize=20,OutlineColour=&H80000000,BorderStyle=3,MarginV=36'",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-movflags", "+faststart",
        str(OUTPUT_MP4),
    ]
    subprocess.run(cmd_final, check=True)
    print(f"SUCCESS: Exported {OUTPUT_MP4} (total planned duration: {sum(d for _, d, _, _ in SEGMENTS)}s)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build MeiSol Business Day 3 90s demo video.")
    parser.add_argument("--write-srt", action="store_true", help="Write synchronized 90s SRT captions.")
    parser.add_argument("--check", action="store_true", help="Check whether all genuine clips exist.")
    parser.add_argument("--assemble", action="store_true", help="Assemble 1080p 30 FPS MP4 via ffmpeg.")
    args = parser.parse_args()

    if args.write_srt or (not args.check and not args.assemble):
        srt = write_srt()
        print(f"Wrote SRT captions: {srt} ({sum(d for _, d, _, _ in SEGMENTS)}s)")
    if args.check:
        ready, missing = check_ready()
        if ready:
            print("READY: All 8 clips present under", CLIPS_DIR)
            return 0
        print("NOT READY — missing clips under", CLIPS_DIR)
        for m in missing:
            print("  -", m)
        return 0
    if args.assemble:
        return assemble()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

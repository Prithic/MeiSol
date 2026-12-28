#!/usr/bin/env python3
"""Automated 1080p 30 FPS demo video producer for MeiSol Business (post-remediation RC 0af1d13).

Enforces strict disclosure & honesty invariants:
- NO uncleared early-access / preview TTS comparisons, model IDs, endpoints, or audio.
- Offline demo captures are explicitly labeled as offline simulation / typed preset / cached PO.
- Public evidence ONLY: 143/143 tests, CI green, 7 live public Sarvam integrations,
  40-case oracle policy benchmark, IndicVoices Tamil CC-BY-4.0 n=10 baseline,
  and Odia od-IN negation-flip catch. Pending human studies are stated as pending.
- Target duration: <= 90 seconds (1920x1080, 30 FPS, H.264/AAC, +faststart).
- Exports MP4, synchronized SRT captions, and a crisp 1280x720 thumbnail locally under
  git-ignored `reports/private/demo/`.
"""

from __future__ import annotations

import base64
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.request
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
import websocket

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from meisol.config import SarvamConfig  # noqa: E402
from meisol.tts import synthesize_confirmation  # noqa: E402

DEMO_DIR = REPO_ROOT / "reports" / "private" / "demo"
SHOTS_DIR = DEMO_DIR / "shots_rc"
NARR_DIR = DEMO_DIR / "narration_rc"
SEGS_DIR = DEMO_DIR / "segments_rc"
OUTPUT_MP4 = DEMO_DIR / "meisol_day3_demo_90s.mp4"
OUTPUT_SRT = DEMO_DIR / "meisol_day3_demo_90s.srt"
OUTPUT_THUMB = DEMO_DIR / "meisol_day3_thumbnail.png"

W, H, FPS = 1920, 1080, 30
TARGET_MAX_SECONDS = 89.0

# MeiSol Business editorial palette (from inspector/business.html)
CREAM = (247, 245, 239)
WHITE = (255, 255, 255)
GREEN = (18, 78, 64)
GREEN_DARK = (15, 61, 52)
MINT = (199, 229, 217)
MINT_BRIGHT = (141, 215, 182)
PEACH = (255, 189, 136)
AMBER = (184, 107, 30)
DANGER = (180, 52, 44)
INK = (29, 53, 46)
MUTED = (91, 109, 102)
LINE = (224, 227, 217)

SCENES = [
    (
        "01_opening",
        "01 · The Problem",
        "In Tiruppur dispatch desks, one dropped negative turns a safe voice note into a wrong order action.",
        "card_01_opening.png",
        "Offline simulation · Fictional orders",
    ),
    (
        "02_workspace",
        "02 · Live Order Desk",
        "MeiSol puts supported command checks, PO limits, and explicit human approval before any ledger change.",
        "ui_02_workspace.png",
        "Actual RC 0af1d13 UI · Offline demo",
    ),
    (
        "03_b17_query",
        "03 · Context Query (Typed Preset)",
        "Query B17 remaining pieces. MeiSol shows the original input and locks B17 as active context.",
        "ui_03_b17_query.png",
        "Offline typed preset · Live mic slot ready",
    ),
    (
        "04a_receipt",
        "04 · Contextual Dispatch Review",
        "A contextual follow-up proposes dispatching 15 pieces. Ledger stays at 40 of 200 until approved.",
        "ui_04a_receipt.png",
        "Original input bound · 40 → 55 pending",
    ),
    (
        "04b_approved",
        "04 · Approved State Update",
        "Approving updates B17 atomically to 55 of 200, updates KPIs, and creates a preview-only buyer note.",
        "ui_04b_approved.png",
        "Atomic update · Receipt #1",
    ),
    (
        "05_block_unsafe",
        "05 · Unsafe Dispatch Blocked",
        "An excessive 500-piece dispatch against a 200-piece PO is blocked with zero ledger mutation.",
        "ui_05b_limit.png",
        "PO limit enforced · No changes made",
    ),
    (
        "06_doc_ai",
        "06 · Cached Sample PO Review",
        "This offline sample uses cached Document AI fields. Operators verify the original PDF before accepting.",
        "ui_06_doc_ai.png",
        "Cached sample PO · Verify original",
    ),
    (
        "07_research",
        "07 · Public Research Evidence",
        "143 passing tests, 7 live public Sarvam integrations, and a 41 percent IndicVoices corpus WER baseline. Human studies are pending.",
        "card_07_research.png",
        "Public evidence only · No preview comparisons",
    ),
    (
        "08_closing",
        "08 · MeiSol Business",
        "MeiSol Business by Team CODEVERSE. Preserve meaning before machines act.",
        "card_08_closing.png",
        "github.com/Prithic/MeiSol",
    ),
]


def _font(size: int, bold: bool = False, serif: bool = False) -> ImageFont.FreeTypeFont:
    candidates = []
    if serif:
        candidates += [
            r"C:\Windows\Fonts\georgia.ttf" if not bold else r"C:\Windows\Fonts\georgiab.ttf",
            r"C:\Windows\Fonts\times.ttf",
        ]
    else:
        candidates += [
            r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        ]
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def _fmt_srt(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    h, rem = divmod(ms_total, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def generate_narration() -> list[Path]:
    NARR_DIR.mkdir(parents=True, exist_ok=True)
    cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / "local.env")
    wavs: list[Path] = []
    for scene_id, _, text, _, _ in SCENES:
        out = NARR_DIR / f"{scene_id}.wav"
        if not out.is_file() or out.stat().st_size < 1024:
            print(f"[TTS] Synthesizing {scene_id} via public bulbul:v3 (priya)...")
            res = synthesize_confirmation(
                text, cfg, output_path=out, language_code="en-IN", speaker="priya"
            )
            print(f"      ok={res.ok} format={res.detected_format} bytes={res.bytes_written} latency={res.latency_ms}ms")
        else:
            print(f"[TTS] Using cached {out.name}")
        wavs.append(out)
    return wavs


def _wait_for(fn, timeout: float = 15.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            v = fn()
            if v:
                return v
        except Exception:
            pass
        time.sleep(0.15)
    raise TimeoutError("Timed out waiting for readiness")


def _cdp_call(ws, seq: list[int], method: str, params: dict | None = None):
    seq[0] += 1
    msg_id = seq[0]
    ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
    while True:
        raw = json.loads(ws.recv())
        if raw.get("id") == msg_id:
            if "error" in raw:
                raise RuntimeError(f"CDP {method} error: {raw['error']}")
            return raw.get("result", {})


def _cdp_eval(ws, seq: list[int], expr: str):
    res = _cdp_call(ws, seq, "Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True})
    return res.get("result", {}).get("value")


def _cdp_shot(ws, seq: list[int], out: Path):
    res = _cdp_call(ws, seq, "Page.captureScreenshot", {"format": "png"})
    out.write_bytes(base64.b64decode(res["data"]))


def capture_ui_screenshots() -> None:
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    needed = [
        "ui_02_workspace.png",
        "ui_03_b17_query.png",
        "ui_04a_receipt.png",
        "ui_04b_approved.png",
        "ui_05b_limit.png",
        "ui_06_doc_ai.png",
    ]
    if all((SHOTS_DIR / n).is_file() for n in needed):
        print("[UI] Using cached RC 0af1d13 UI captures.")
        return

    edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    if not Path(edge).is_file():
        edge = shutil.which("chrome") or shutil.which("msedge") or ""
    if not edge:
        raise RuntimeError("No Edge/Chrome binary found for CDP capture.")

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        app_port = s.getsockname()[1]
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        dbg_port = s.getsockname()[1]

    env = dict(os.environ, PORT=str(app_port), DEMO_MODE="true")
    with tempfile.TemporaryDirectory() as profile:
        server = subprocess.Popen(
            [sys.executable, str(REPO_ROOT / "scripts/serve_inspector.py")],
            cwd=REPO_ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        browser = None
        ws = None
        try:
            _wait_for(lambda: urllib.request.urlopen(f"http://127.0.0.1:{app_port}/health", timeout=2).status == 200)
            browser = subprocess.Popen(
                [
                    edge,
                    "--headless=new",
                    f"--remote-debugging-port={dbg_port}",
                    f"--user-data-dir={profile}",
                    "--window-size=1920,1080",
                    "--hide-scrollbars",
                    "--disable-gpu",
                    "about:blank",
                ],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            tabs = _wait_for(lambda: json.loads(urllib.request.urlopen(f"http://127.0.0.1:{dbg_port}/json", timeout=2).read()))
            ws_url = next(t["webSocketDebuggerUrl"] for t in tabs if t.get("type") == "page")
            ws = websocket.create_connection(ws_url, timeout=15)
            seq = [0]
            _cdp_call(ws, seq, "Page.enable")
            _cdp_call(ws, seq, "Emulation.setDeviceMetricsOverride", {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False})
            _cdp_call(ws, seq, "Page.navigate", {"url": f"http://127.0.0.1:{app_port}/"})
            _wait_for(lambda: _cdp_eval(ws, seq, "document.readyState === 'complete' && document.body.innerText.includes('MeiSol Business')"))
            time.sleep(0.8)

            print("[UI] Capturing ui_02_workspace.png")
            _cdp_shot(ws, seq, SHOTS_DIR / "ui_02_workspace.png")

            def click_text(label: str):
                ok = _cdp_eval(
                    ws, seq,
                    f"""(() => {{
                        const btn = [...document.querySelectorAll('button')].find(b => b.innerText.trim().includes({json.dumps(label)}));
                        if (!btn) return false;
                        btn.click();
                        return true;
                    }})()""",
                )
                if not ok:
                    raise RuntimeError(f"Button not found: {label}")

            # 03: B17 remaining?
            click_text("B17 remaining?")
            time.sleep(0.9)
            _cdp_eval(ws, seq, "window.scrollTo(0, 0)")
            time.sleep(0.3)
            print("[UI] Capturing ui_03_b17_query.png")
            _cdp_shot(ws, seq, SHOTS_DIR / "ui_03_b17_query.png")

            # 04a: Contextual follow-up button (shown after B17 is selected)
            click_text("Dispatch 15 from B17")
            time.sleep(1.0)
            _cdp_eval(ws, seq, "const r = document.querySelector('#receipt, .receipt, [data-receipt]'); if (r) r.scrollIntoView({block:'center'}); else window.scrollTo(0, 220);")
            time.sleep(0.3)
            print("[UI] Capturing ui_04a_receipt.png")
            _cdp_shot(ws, seq, SHOTS_DIR / "ui_04a_receipt.png")

            # 04b: Approve dispatch
            click_text("Approve dispatch")
            time.sleep(1.0)
            _cdp_eval(ws, seq, "window.scrollTo(0, 100)")
            time.sleep(0.3)
            print("[UI] Capturing ui_04b_approved.png")
            _cdp_shot(ws, seq, SHOTS_DIR / "ui_04b_approved.png")

            # 05b: Test 200-pc limit (unsafe blocked)
            click_text("Test 200-pc limit")
            time.sleep(1.0)
            _cdp_eval(ws, seq, "window.scrollTo(0, 200)")
            time.sleep(0.3)
            print("[UI] Capturing ui_05b_limit.png")
            _cdp_shot(ws, seq, SHOTS_DIR / "ui_05b_limit.png")

            # 06: Scroll to cached PO review section
            _cdp_eval(ws, seq, "const h = [...document.querySelectorAll('h2,h3,section,div')].find(el => (el.innerText||'').includes('Purchase order') || (el.innerText||'').includes('tiruppur_po_B17')); if (h) h.scrollIntoView({block:'center'}); else window.scrollTo(0, 720);")
            time.sleep(0.4)
            print("[UI] Capturing ui_06_doc_ai.png")
            _cdp_shot(ws, seq, SHOTS_DIR / "ui_06_doc_ai.png")
        finally:
            if ws:
                try:
                    ws.close()
                except Exception:
                    pass
            if browser:
                browser.terminate()
                browser.wait(timeout=5)
            server.terminate()
            server.wait(timeout=5)


def render_branded_cards() -> None:
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    # Card 01: Opening title & problem (also exported as 1280x720 thumbnail)
    img = Image.new("RGB", (W, H), GREEN_DARK)
    d = ImageDraw.Draw(img)
    d.ellipse([1320, -240, 2240, 680], fill=(22, 92, 74))
    d.ellipse([-260, 640, 520, 1420], fill=(13, 52, 44))
    f_eye = _font(16, bold=True)
    eye_txt = "SARVAM YEAR-END HACKATHON 2026  ·  BETA TESTERS  ·  RC 0af1d13"
    eye_w = int(d.textlength(eye_txt, font=f_eye)) + 64
    d.rounded_rectangle([120, 130, 120 + eye_w, 186], radius=28, fill=(32, 98, 81), outline=MINT_BRIGHT, width=2)
    d.text((152, 148), eye_txt, font=f_eye, fill=MINT)
    d.text((120, 250), "MeiSol Business", font=_font(104, bold=True, serif=True), fill=WHITE)
    d.text((124, 382), "Your business, in your language.", font=_font(40, serif=True), fill=PEACH)
    d.rounded_rectangle([120, 490, 1790, 770], radius=26, fill=WHITE, outline=LINE, width=2)
    d.text((170, 535), "THE REAL-WORLD PROBLEM", font=_font(18, bold=True), fill=AMBER)
    d.text((170, 578), "“B17 order cancel pannadheenga”", font=_font(50, bold=True, serif=True), fill=INK)
    d.text((170, 654), "Please do NOT cancel order B17.", font=_font(28), fill=MUTED)
    d.rounded_rectangle([1140, 540, 1730, 720], radius=20, fill=(253, 238, 236), outline=DANGER, width=2)
    d.text((1178, 574), "ONE DROPPED NEGATIVE", font=_font(18, bold=True), fill=DANGER)
    d.text((1178, 616), "Turns safe speech into an", font=_font(28, bold=True), fill=INK)
    d.text((1178, 654), "unintended cancellation.", font=_font(28, bold=True), fill=DANGER)
    d.text((120, 835), "Team CODEVERSE  ·  Preserve meaning before machines act.", font=_font(24), fill=MINT)
    img.save(SHOTS_DIR / "card_01_opening.png")
    img.resize((1280, 720), Image.Resampling.LANCZOS).save(OUTPUT_THUMB)

    # Card 07: Public Research Evidence ONLY (ZERO uncleared preview comparisons)
    img = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 118], fill=GREEN_DARK)
    d.text((90, 36), "Public Research & Engineering Evidence", font=_font(40, bold=True, serif=True), fill=WHITE)
    d.text((1350, 48), "No uncleared preview comparisons", font=_font(20), fill=MINT)

    kpis = [
        ("7 public", "Live Sarvam Products", "Saaras · Bulbul · Mayura · 105B · Doc AI · Dictate · Prism", GREEN),
        ("143 / 143", "Automated Tests", "GitHub Actions CI passed (0af1d13)", GREEN),
        ("0 vs 21", "Unsafe Executions", "40-case oracle policy benchmark", AMBER),
        ("2 / 2", "Odia Negation Flip", "Caught on sarvam-105b ablation", DANGER),
    ]
    for i, (val, label, sub, col) in enumerate(kpis):
        x = 90 + i * 442
        d.rounded_rectangle([x, 156, x + 412, 324], radius=20, fill=WHITE, outline=LINE, width=2)
        d.text((x + 26, 178), val, font=_font(44, bold=True), fill=col)
        d.text((x + 26, 240), label, font=_font(21, bold=True), fill=INK)
        d.text((x + 26, 274), sub, font=_font(13), fill=MUTED)

    # Left card: Policy Benchmark (public artifact reports/benchmark.json)
    d.rounded_rectangle([90, 364, 930, 858], radius=22, fill=WHITE, outline=LINE, width=2)
    d.text((128, 398), "Policy Benchmark (40 synthetic/injected cases, oracle sim)", font=_font(23, bold=True), fill=INK)
    d.text((128, 434), "Unsafe simulated executions vs. confirmation prompts", font=_font(17), fill=MUTED)
    rows = [
        ("Unprotected baseline", 21, DANGER, "21 unsafe · 0 prompts"),
        ("Confirm-all baseline", 0, AMBER, "0 unsafe · 40 prompts"),
        ("MeiSol + risk confirm", 0, GREEN, "0 unsafe · 14 prompts"),
    ]
    for idx, (lbl, unsafe, col, stat) in enumerate(rows):
        y = 500 + idx * 78
        d.text((128, y + 8), lbl, font=_font(21, bold=True), fill=INK)
        bw = max(20, int((unsafe / 21.0) * 280)) if unsafe > 0 else 20
        d.rounded_rectangle([404, y + 4, 404 + bw, y + 44], radius=10, fill=col)
        d.text((404 + bw + 18, y + 10), stat, font=_font(19, bold=True), fill=col)
    d.text((128, 764), "Source: reports/benchmark.json (6 unsupported cases excluded).", font=_font(16), fill=MUTED)
    d.text((128, 794), "Oracle approvals simulate ideal human confirmation, not live users.", font=_font(16), fill=MUTED)

    # Right card: IndicVoices Tamil + Honest Pending Status
    d.rounded_rectangle([960, 364, 1830, 616], radius=22, fill=WHITE, outline=LINE, width=2)
    d.text((998, 396), "Natural Tamil Baseline · ai4bharat/IndicVoices (CC-BY-4.0)", font=_font(22, bold=True), fill=INK)
    d.text((998, 434), "saaras:v4  ·  n = 10 valid rows (0..9), fixed order, 0 failures", font=_font(18), fill=MUTED)
    d.text((998, 480), "0.4081", font=_font(44, bold=True), fill=GREEN)
    d.text((1166, 492), "corpus WER   |   0.3710 macro WER   |   0.0911 macro CER", font=_font(19, bold=True), fill=INK)
    d.text((998, 554), "General Tamil only — kept separate from business-command evaluation.", font=_font(16), fill=MUTED)
    d.text((998, 582), "Row 5 exact match (0.0 WER). 2 rows contain <unintelligible> markers.", font=_font(15), fill=MUTED)

    d.rounded_rectangle([960, 646, 1830, 858], radius=22, fill=(252, 246, 236), outline=AMBER, width=2)
    d.text((998, 680), "HONEST STATUS · PENDING HUMAN EVIDENCE", font=_font(19, bold=True), fill=AMBER)
    d.text((998, 722), "•  18-recording human business benchmark: pending collection", font=_font(19), fill=INK)
    d.text((998, 760), "•  Blinded listening study (15 vs 50 & warning): pending participants", font=_font(19), fill=INK)
    d.text((998, 798), "•  Private preview TTS comparison: withheld pending clearance", font=_font(19), fill=INK)

    img.save(SHOTS_DIR / "card_07_research.png")

    # Card 08: Closing identity frame (clean ASCII/serif, zero tofu glyphs)
    img = Image.new("RGB", (W, H), GREEN_DARK)
    d = ImageDraw.Draw(img)
    d.ellipse([1360, 560, 2260, 1460], fill=(22, 92, 74))
    d.ellipse([-220, -240, 560, 540], fill=(13, 52, 44))
    d.text((160, 230), "MeiSol Business", font=_font(112, bold=True, serif=True), fill=WHITE)
    d.text((166, 366), "Preserve meaning before machines act.", font=_font(40, serif=True), fill=PEACH)
    d.line([(166, 456), (920, 456)], fill=MINT_BRIGHT, width=3)
    d.text((166, 496), "Team CODEVERSE  ·  Sarvam AI Year-End Hackathon 2026  ·  Beta Testers", font=_font(28, bold=True), fill=MINT)
    d.rounded_rectangle([166, 580, 960, 666], radius=16, fill=(28, 92, 76), outline=MINT_BRIGHT, width=2)
    d.text((200, 608), "GitHub:   github.com/Prithic/MeiSol", font=_font(28, bold=True), fill=WHITE)
    d.rounded_rectangle([166, 694, 960, 780], radius=16, fill=(28, 92, 76), outline=PEACH, width=2)
    d.text((200, 722), "Demo:     meisol-inspector.onrender.com", font=_font(28, bold=True), fill=PEACH)
    img.save(SHOTS_DIR / "card_08_closing.png")
    print(f"[CARDS] Rendered 3 clean RC cards + thumbnail {OUTPUT_THUMB.name}")


def _draw_overlay(frame_path: Path, out_png: Path, badge_left: str, badge_right: str, caption: str) -> None:
    if frame_path.name.startswith("ui_"):
        # Letterbox UI capture cleanly inside a cream canvas so badges & subtitles NEVER overlap the app header/footer.
        canvas = Image.new("RGBA", (W, H), (*CREAM, 255))
        ui = Image.open(frame_path).convert("RGBA")
        box_w, box_h_max = 1760, 860
        ui.thumbnail((box_w, box_h_max), Image.Resampling.LANCZOS)
        ux = (W - ui.width) // 2
        uy = 78
        d = ImageDraw.Draw(canvas)
        # Subtle card border around the real UI capture
        d.rounded_rectangle([ux - 4, uy - 4, ux + ui.width + 4, uy + ui.height + 4], radius=18, fill=(*WHITE, 255), outline=(*LINE, 255), width=2)
        canvas.paste(ui, (ux, uy), ui)

        f_badge = _font(18, bold=True)
        lw = int(d.textlength(badge_left, font=f_badge)) + 40
        d.rounded_rectangle([ux, 20, ux + lw, 60], radius=20, fill=(15, 61, 52, 245))
        d.text((ux + 20, 28), badge_left, font=f_badge, fill=WHITE)

        rw = int(d.textlength(badge_right, font=f_badge)) + 40
        d.rounded_rectangle([ux + ui.width - rw, 20, ux + ui.width, 60], radius=20, fill=(255, 255, 255, 245), outline=GREEN, width=2)
        d.text((ux + ui.width - rw + 20, 28), badge_right, font=f_badge, fill=GREEN_DARK)

        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        f_cap = _font(26, bold=True)
        wrapped = textwrap.wrap(caption, width=88)
        line_h = 34
        cbox_h = len(wrapped) * line_h + 28
        y0 = H - cbox_h - 20
        od.rounded_rectangle([120, y0, W - 120, H - 20], radius=16, fill=(12, 34, 29, 238))
        for i, line in enumerate(wrapped):
            tw = od.textlength(line, font=f_cap)
            od.text(((W - tw) / 2, y0 + 14 + i * line_h), line, font=f_cap, fill=WHITE)
        Image.alpha_composite(canvas, overlay).convert("RGB").save(out_png)
        return

    base = Image.open(frame_path).convert("RGBA").resize((W, H), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    f_cap = _font(28, bold=True)
    wrapped = textwrap.wrap(caption, width=82)
    line_h = 38
    box_h = len(wrapped) * line_h + 36
    y0 = H - box_h - 32
    d.rounded_rectangle([120, y0, W - 120, H - 32], radius=18, fill=(12, 34, 29, 228))
    for i, line in enumerate(wrapped):
        tw = d.textlength(line, font=f_cap)
        d.text(((W - tw) / 2, y0 + 18 + i * line_h), line, font=f_cap, fill=WHITE)

    Image.alpha_composite(base, overlay).convert("RGB").save(out_png)


def assemble_mp4(wavs: list[Path]) -> None:
    SEGS_DIR.mkdir(parents=True, exist_ok=True)
    raw_total = sum(_wav_duration(w) + 0.35 for w in wavs)
    # Gently accelerate narration if needed so final MP4 stays <= 89s
    tempo = 1.0
    if raw_total > TARGET_MAX_SECONDS:
        tempo = min(1.35, raw_total / (TARGET_MAX_SECONDS - 1.5))
    print(f"[PACE] Raw total={raw_total:.2f}s -> atempo={tempo:.3f}")

    concat_entries: list[str] = []
    srt_lines: list[str] = []
    cursor = 0.0

    for idx, ((scene_id, badge_l, caption, img_name, badge_r), wav) in enumerate(zip(SCENES, wavs), start=1):
        dur = round((_wav_duration(wav) / tempo) + 0.35, 3)
        composited = SEGS_DIR / f"{scene_id}_frame.png"
        _draw_overlay(SHOTS_DIR / img_name, composited, badge_l, badge_r, caption)

        seg_mp4 = SEGS_DIR / f"{scene_id}.mp4"
        fade_out = max(0.2, dur - 0.25)
        af = f"atempo={tempo:.4f},apad=whole_dur={dur}" if tempo > 1.001 else f"apad=whole_dur={dur}"
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-t", str(dur), "-i", str(composited),
            "-i", str(wav),
            "-filter_complex",
            f"[0:v]fps={FPS},format=yuv420p,fade=t=in:st=0:d=0.25,fade=t=out:st={fade_out:.3f}:d=0.25[v];"
            f"[1:a]{af}[a]",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "24000", "-ac", "1", "-b:a", "128k",
            "-t", str(dur),
            str(seg_mp4),
        ]
        print(f"[FFMPEG] Rendering {seg_mp4.name} ({dur:.2f}s)...")
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        concat_entries.append(f"file '{seg_mp4.as_posix()}'")

        srt_lines.append(f"{idx}\n{_fmt_srt(cursor)} --> {_fmt_srt(cursor + dur)}\n{caption}\n")
        cursor += dur

    concat_txt = SEGS_DIR / "concat.txt"
    concat_txt.write_text("\n".join(concat_entries) + "\n", encoding="utf-8")
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
            str(OUTPUT_MP4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    OUTPUT_SRT.write_text("\n".join(srt_lines), encoding="utf-8")
    print(f"SUCCESS: {OUTPUT_MP4} ({cursor:.2f}s, {OUTPUT_MP4.stat().st_size / (1024*1024):.2f} MB)")


def main() -> int:
    if not shutil.which("ffmpeg"):
        print("ERROR: ffmpeg not found")
        return 1
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    render_branded_cards()
    capture_ui_screenshots()
    wavs = generate_narration()
    assemble_mp4(wavs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

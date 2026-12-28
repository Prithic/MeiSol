#!/usr/bin/env python3
"""Release-candidate local/public backend for the MeiSol Order-Desk Inspector.

Security & reliability guarantees:
- Server-generated session tokens (`GET /api/session`) and LRU session isolation.
- Expiring (120s), one-use confirmation challenges bound to exact action + state version.
- Rate limiting (`429`) ACTUALLY enforced on all live-API endpoints.
- Global live-API call budget + bounded concurrency semaphore.
- Bounded audio upload (`POST /api/transcribe_upload`, max 2 MB) with immediate cleanup.
- Document AI fictional PO constraint enforcement (order B17 max authorized qty = 200).
- Exportable sanitized Voice Receipt JSON (`GET /api/receipts/export`).
- Zero secrets or private preview identifiers ever returned to the client.
"""

from __future__ import annotations

import base64
import json
import os
import re
import secrets
import sys
import tempfile
import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from meisol.business import Desk, DeskError
from meisol.config import SarvamConfig  # noqa: E402
from meisol.doc_dictate import compare_with_dictate  # noqa: E402
from meisol.intent import extract_intent  # noqa: E402
from meisol.models import AuthorizationDecision, VerificationResult, Polarity, ProposedAction  # noqa: E402
from meisol.pipeline import run_text_pipeline  # noqa: E402
from meisol.prism import assess_ambiguity  # noqa: E402
from meisol.saaras import transcribe_file  # noqa: E402
from meisol.simulator import SessionBoundConfirmation, SimulatedOrderStore  # noqa: E402
from meisol.translate import checked_readback, translate_confirmation  # noqa: E402
from meisol.tts import synthesize_confirmation  # noqa: E402

INDEX_HTML = REPO_ROOT / "inspector" / "index.html"
PO_JSON_PATH = REPO_ROOT / "data" / "fixtures" / "tiruppur_po_B17_extracted.json"
PRIVATE_AUDIO_DIR = REPO_ROOT / "reports" / "private"

MAX_JSON_BYTES = 65_536
MAX_AUDIO_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_SESSIONS = 100
SESSION_IDLE_SECONDS = 1800
MAX_RATE_KEYS = 1024
RATE_LIMIT_PER_MIN = int(os.environ.get("RATE_LIMIT_PER_MIN", "15"))
CONFIRM_TTL_SECONDS = int(os.environ.get("CONFIRM_TTL_SECONDS", "120"))
MAX_GLOBAL_LIVE_CALLS = int(os.environ.get("MAX_GLOBAL_LIVE_CALLS", "100"))
MAX_CONCURRENT_LIVE_CALLS = int(os.environ.get("MAX_CONCURRENT_LIVE_CALLS", "3"))
# Optional path to persist global live-call reservations atomically across restarts.
BUDGET_FILE = Path(os.environ["MEISOL_BUDGET_FILE"]) if os.environ.get("MEISOL_BUDGET_FILE", "").strip() else None
# When true, live API endpoints require a matching X-MeiSol-Live-Token header.
# Fails closed if enabled without MEISOL_LIVE_TOKEN configured server-side.
REQUIRE_LIVE_TOKEN = os.environ.get("MEISOL_REQUIRE_LIVE_TOKEN", "false").lower() in ("1", "true", "yes")
LIVE_ACCESS_TOKEN = os.environ.get("MEISOL_LIVE_TOKEN", "").strip()
DEMO_MODE = os.environ.get("DEMO_MODE", "true").lower() in ("1", "true", "yes")
AUDIO_RETENTION_SECONDS = 600

_SAFE_SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{6,64}$")
_LOCK = threading.Lock()
_LIVE_SEM = threading.Semaphore(MAX_CONCURRENT_LIVE_CALLS)
_GLOBAL_LIVE_CALLS = 0
_IP_HITS: dict[str, list[float]] = {}
_SESSIONS: OrderedDict[str, SessionState] = OrderedDict()


def _load_po_context() -> dict[str, object]:
    if PO_JSON_PATH.is_file():
        return json.loads(PO_JSON_PATH.read_text(encoding="utf-8"))
    return {
        "provenance": "fallback_fixture",
        "extracted_fields": {"order_id": "B17", "authorized_quantity": 200, "total_amount_inr": 150000},
    }


PO_CONTEXT = _load_po_context()


@dataclass
class SessionState:
    session_id: str
    touched: float = field(default_factory=time.monotonic)
    desk_lock: threading.Lock = field(default_factory=threading.Lock)
    desk: Desk = field(default_factory=Desk)
    store: SimulatedOrderStore = field(default_factory=SimulatedOrderStore)
    pending_confirmation: SessionBoundConfirmation | None = None
    pending_created_at: float = 0.0
    pending_transcript: str = ""
    challenge: str = ""
    receipts: list[dict[str, object]] = field(default_factory=list)


def _prune_old_audio() -> None:
    if not PRIVATE_AUDIO_DIR.is_dir():
        return
    now = time.time()
    for p in PRIVATE_AUDIO_DIR.glob("inspector_confirm_*.wav"):
        try:
            if now - p.stat().st_mtime > AUDIO_RETENTION_SECONDS:
                p.unlink(missing_ok=True)
        except OSError:
            pass


def _check_rate_limit(ip: str) -> bool:
    now = time.monotonic()
    with _LOCK:
        if ip not in _IP_HITS and len(_IP_HITS) >= MAX_RATE_KEYS:
            for key, times in list(_IP_HITS.items()):
                if not times or now - times[-1] >= 60:
                    del _IP_HITS[key]
            if len(_IP_HITS) >= MAX_RATE_KEYS:
                return False
        hits = [t for t in _IP_HITS.get(ip, []) if now - t < 60.0]
        if len(hits) >= RATE_LIMIT_PER_MIN:
            _IP_HITS[ip] = hits
            return False
        hits.append(now)
        _IP_HITS[ip] = hits
        return True


def _read_budget_count(path: Path) -> int:
    if not path.exists():
        return 0
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or type(raw.get("used")) is not int or raw["used"] < 0:
        raise ValueError("Invalid budget state file")
    return int(raw["used"])


def _write_budget_count(path: Path, used: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps({"used": used, "limit": MAX_GLOBAL_LIVE_CALLS}), encoding="utf-8")
    tmp.replace(path)


def _consume_live_budget(calls: int = 1) -> bool:
    """Reserve global live-call budget atomically; fails closed on corrupt/unwritable state."""
    global _GLOBAL_LIVE_CALLS
    with _LOCK:
        if calls < 1:
            return False
        if BUDGET_FILE is not None:
            try:
                current = _read_budget_count(BUDGET_FILE)
                if current + calls > MAX_GLOBAL_LIVE_CALLS:
                    _GLOBAL_LIVE_CALLS = current
                    return False
                new_val = current + calls
                _write_budget_count(BUDGET_FILE, new_val)
                _GLOBAL_LIVE_CALLS = new_val
                return True
            except Exception:
                return False
        if _GLOBAL_LIVE_CALLS + calls > MAX_GLOBAL_LIVE_CALLS:
            return False
        _GLOBAL_LIVE_CALLS += calls
        return True


def _live_key_available() -> bool:
    if DEMO_MODE:
        return False
    if os.environ.get("SARVAM_API_KEY", "").strip():
        return True
    try:
        SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
        return True
    except Exception:
        return False


def _get_or_create_session(session_id: str | None) -> SessionState:
    with _LOCK:
        now = time.monotonic()
        for key, state in list(_SESSIONS.items()):
            if now - state.touched >= SESSION_IDLE_SECONDS:
                del _SESSIONS[key]
        if session_id is not None:
            if session_id not in _SESSIONS:
                raise KeyError("Unknown session")
            _SESSIONS[session_id].touched = now
            _SESSIONS.move_to_end(session_id)
            return _SESSIONS[session_id]
        sid = f"ms-{secrets.token_urlsafe(24)}"
        state = SessionState(session_id=sid)
        _SESSIONS[sid] = state
        while len(_SESSIONS) > MAX_SESSIONS:
            _SESSIONS.popitem(last=False)
        return state


def _serialize_orders(store: SimulatedOrderStore) -> dict[str, dict[str, object]]:
    return {
        k: {
            "order_id": v.order_id,
            "status": v.status.value,
            "quantity": v.quantity,
            "amount_inr": v.amount_inr,
            "item": v.item,
        }
        for k, v in store.orders.items()
    }


def compare_copy(store, proposed):
    """Apply the affirmative proposal to a disposable copy without contracts."""
    copy = SimulatedOrderStore(orders=store.snapshot(), state_version=store.state_version)
    if proposed.polarity == Polarity.AFFIRMATIVE:
        copy.apply(proposed, VerificationResult(decision=AuthorizationDecision.ALLOW), session_id="copy")
    return copy


def describe(store, target):
    order = store.orders.get(target)
    return f"{target} · {order.status.value} · {order.quantity} pieces" if order else "No matching order"



def _build_proposed(payload: dict[str, object]) -> ProposedAction:
    return ProposedAction(
        action=str(payload.get("action") or "cancel_order"),
        polarity=Polarity(str(payload.get("polarity") or "affirmative")),
        identifier=payload.get("identifier") or None,
        amount_inr=Decimal(str(payload["amount_inr"])) if payload.get("amount_inr") not in (None, "") else None,
        quantity=Decimal(str(payload["quantity"])) if payload.get("quantity") not in (None, "") else None,
        simulated=True,
    )


def _check_po_constraint(proposed: ProposedAction) -> str | None:
    """Enforce Document AI extracted PO business constraints deterministically."""
    fields = PO_CONTEXT.get("extracted_fields")
    if not isinstance(fields, dict):
        return None
    po_id = str(fields.get("order_id", "")).upper()
    max_qty = fields.get("authorized_quantity")
    if (
        proposed.action.strip().lower() in ("update_quantity", "dispatch_order")
        and proposed.identifier
        and proposed.identifier.strip().upper().replace("-", "") == po_id
        and proposed.quantity is not None
        and max_qty is not None
        and proposed.quantity > Decimal(str(max_qty))
    ):
        return (
            f"PO constraint violation: Document AI extracted authorized_quantity={max_qty} "
            f"for {po_id}, but proposed quantity is {proposed.quantity}."
        )
    return None


def _append_receipt(
    sess: SessionState,
    *,
    proposed: ProposedAction,
    semantic_verdict: str,
    decision: str,
    state_changed: bool,
    summary: str,
    source: str,
) -> dict[str, object]:
    receipt = {
        "receipt_id": f"rcpt-{uuid.uuid4().hex[:8]}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": source,
        "action": proposed.action,
        "identifier": proposed.identifier,
        "polarity": proposed.polarity.value,
        "quantity": str(proposed.quantity) if proposed.quantity is not None else None,
        "amount_inr": str(proposed.amount_inr) if proposed.amount_inr is not None else None,
        "semantic_verdict": semantic_verdict,
        "authorization_decision": decision,
        "state_changed": state_changed,
        "state_version": sess.store.state_version,
        "summary": summary,
    }
    sess.receipts.append(receipt)
    if len(sess.receipts) > 30:
        sess.receipts = sess.receipts[-30:]
    return receipt


def check_pdf(pdf):
    if not 16 <= len(pdf) <= MAX_AUDIO_UPLOAD_BYTES or not pdf.startswith(b"%PDF-") or b"%%EOF" not in pdf[-1024:]:
        raise DeskError("Choose a valid PDF up to 2 MB.")
    if not re.match(rb"%PDF-[12]\.\d", pdf) or b"startxref" not in pdf or b"/Encrypt" in pdf:
        raise DeskError("Use an unencrypted purchase order PDF.")


def valid_audio(data, ext):
    if ext == "webm":
        return data.startswith(b"\x1aE\xdf\xa3") and b"webm" in data[:128] and b"A_OPUS" in data
    if ext != "wav":
        return False
    import io
    import wave
    import struct
    try:
        with wave.open(io.BytesIO(data)) as audio:
            frames = audio.getnframes()
            if audio.getsampwidth() != 2 or not 0.1 <= frames / audio.getframerate() <= 30:
                return False
            raw = audio.readframes(frames)
            return len(raw) == frames * audio.getnchannels() * 2 and any(raw)
    except (ValueError, EOFError, wave.Error, struct.error, ZeroDivisionError):
        return False


class InspectorHandler(BaseHTTPRequestHandler):
    timeout = 15

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; media-src 'self' blob: data:; object-src 'none'; base-uri 'none'; frame-ancestors 'self'")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return

    def _client_ip(self) -> str:
        return self.client_address[0]

    def _require_session(self, body: dict[str, object] | None = None) -> SessionState | None:
        sid = self._session_id_from_request(body)
        if sid:
            try:
                return _get_or_create_session(sid)
            except KeyError:
                pass
        self._send_json({"error": "A valid server-issued session is required."}, 401)
        return None

    def _session_id_from_request(self, body: dict[str, object] | None = None) -> str | None:
        header_sid = self.headers.get("X-MeiSol-Session", "").strip()
        if header_sid:
            return header_sid
        if body and body.get("session_id"):
            return str(body["session_id"]).strip()
        return None

    def _send_json(self, data: dict[str, object], status: int = 200) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _guard_live_api(self, calls: int = 1) -> tuple[bool, int, str]:
        if DEMO_MODE:
            return False, 503, "Interactive demo mode is enabled. No live provider calls are made."
        if not _live_key_available():
            return False, 503, "Interactive demo mode: live Sarvam API key is not configured on this server."
        if REQUIRE_LIVE_TOKEN:
            import hmac
            if not LIVE_ACCESS_TOKEN:
                return False, 503, "Live access is disabled (server token not configured)."
            supplied = (self.headers.get("X-MeiSol-Live-Token") or "").strip()
            if not supplied or not hmac.compare_digest(supplied, LIVE_ACCESS_TOKEN):
                return False, 403, "Separate live-session authorization is required."
        if not _check_rate_limit(self._client_ip()):
            return False, 429, f"Rate limit exceeded ({RATE_LIMIT_PER_MIN} live requests/minute)."
        if not _consume_live_budget(calls):
            return False, 429, "Server live-API demo budget exhausted."
        return True, 200, ""

    def do_GET(self) -> None:  # noqa: N802
        _prune_old_audio()
        path = self.path.split("?", 1)[0]

        if path == "/health":
            self._send_json(
                {
                    "ok": True,
                    "service": "meisol-inspector",
                    "demo_mode": DEMO_MODE,
                    "live_key_configured": _live_key_available(),
                    "live_token_required": REQUIRE_LIVE_TOKEN,
                    "budget_persistent": BUDGET_FILE is not None,
                    "global_live_calls_used": _GLOBAL_LIVE_CALLS,
                    "global_live_calls_limit": MAX_GLOBAL_LIVE_CALLS,
                }
            )
            return

        if path == "/sample.pdf":
            pdf = PO_JSON_PATH.with_name("tiruppur_po_B17.pdf").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type","application/pdf")
            self.send_header("Content-Disposition",'attachment; filename="B17.pdf"')
            self.end_headers()
            self.wfile.write(pdf)
            return
        if path in ("/", "/index.html", "/lab"):
            html = (INDEX_HTML if path == "/lab" else INDEX_HTML.with_name("business.html")).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if path == "/api/session":
            sess = _get_or_create_session(None)
            self._send_json(
                {
                    "session_id": sess.session_id,
                    "demo_mode": DEMO_MODE,
                    "live_key_configured": _live_key_available(),
                    "live_token_required": REQUIRE_LIVE_TOKEN,
                }
            )
            return

        if path == "/api/po":
            self._send_json(PO_CONTEXT)
            return

        if path == "/api/state":
            sess = self._require_session()
            if sess is None:
                return
            self._send_json(
                {
                    "session_id": sess.session_id,
                    "state_version": sess.store.state_version,
                    "demo_mode": DEMO_MODE,
                    "live_key_configured": _live_key_available(),
                    "orders": _serialize_orders(sess.store),
                    "receipts": list(reversed(sess.receipts)),
                }
            )
            return

        if path == "/desk/export":
            sess = self._require_session()
            if sess is None:
                return
            with sess.desk_lock:
                raw = json.dumps(sess.desk.export_receipts(), ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="meisol_business_receipts.json"')
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if path == "/api/receipts/export":
            sess = self._require_session()
            if sess is None:
                return
            payload = {
                "service": "MeiSol Voice Receipt Export",
                "exported_at": datetime.now(timezone.utc).isoformat(),
                "simulated_only": True,
                "confidential_data_included": False,
                "receipts": sess.receipts,
            }
            raw = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="meisol_voice_receipts.json"')
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if path.startswith("/api/audio/"):
            sess = self._require_session()
            if sess is None:
                return
            sid = path.removeprefix("/api/audio/")
            if sid != sess.session_id:
                self._send_json({"error": "Audio belongs to another session."}, 403)
                return
            audio_path = PRIVATE_AUDIO_DIR / f"inspector_confirm_{sid}.wav"
            if audio_path.is_file():
                audio = audio_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(audio)))
                self.end_headers()
                self.wfile.write(audio)
                return
            self._send_json({"error": "No confirmation audio generated for this session."}, 404)
            return

        self._send_json({"error": "Not found"}, 404)

    def _business(self, sess, body):
        from meisol.business import extract_po, validate_po
        op = self.path.split("/")[-1]
        try:
            if op == "po":
                fixture = PO_JSON_PATH.with_name("tiruppur_po_B17.pdf")
                cached = body.get("cached") is True
                pdf = fixture.read_bytes() if cached else base64.b64decode(body.get("pdf",""),validate=True)
                check_pdf(pdf)
                if pdf == fixture.read_bytes():
                    body = validate_po({**PO_CONTEXT["extracted_fields"],"customer":"MeiSol Demo Retail"})
                    body["origin"] = "Cached demo PDF"
                else:
                    ok,status,msg = self._guard_live_api(12)
                    if not ok:
                        self._send_json({"error":msg+" Try the sample PDF."},status)
                        return
                    from sarvamai import SarvamAI
                    with _LIVE_SEM:
                        cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
                        body = extract_po(SarvamAI(api_subscription_key=cfg.api_key,timeout=10),pdf)
                    body["origin"] = "Document AI • check against original"
            elif op == "speech":
                lang = body.get("lang")
                if lang not in ("en-IN","ta-IN","hi-IN","te-IN","kn-IN","ml-IN"):
                    raise DeskError("Select a supported language.")
                with sess.desk_lock:
                    text = sess.desk.speech
                if not text or text != body.get("text"):
                    raise DeskError("Please request the current receipt again.")
                ok,status,msg = self._guard_live_api(1 if lang=="en-IN" else 2)
                if not ok:
                    self._send_json({"error":msg},status)
                    return
                with _LIVE_SEM, tempfile.TemporaryDirectory() as folder:
                    cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
                    if lang != "en-IN":
                        tr = translate_confirmation(text,cfg,target_language_code=lang)
                        text = checked_readback(text, tr, lang)
                        if not text:
                            raise DeskError("Translation unverified. Check the original receipt or select English.")
                    path = Path(folder)/"note.wav"
                    synthesize_confirmation(text,cfg,output_path=path,language_code=lang)
                    audio = base64.b64encode(path.read_bytes()).decode()
                self._send_json({"text":text,"audio":audio})
                return
            elif op not in ("state","command","decision","note"):
                raise DeskError("Unknown operation.")
            with sess.desk_lock:
                data = sess.desk.operate(op,body,sess.session_id,CONFIRM_TTL_SECONDS)
                if op != "state":
                    sess.desk.speech = data["message"]
                data = json.loads(json.dumps(data))
            self._send_json(data)
        except (ValueError,TypeError) as exc:
            # Never forward SDK payloads, URLs or document content.
            safe = str(exc) if isinstance(exc, DeskError) else "Check the file or request and try again."
            self._send_json({"error":safe},400)
        except Exception:
            self._send_json({"error":"Service unavailable. Try the sample order or type an instruction."},502)


    def do_POST(self) -> None:  # noqa: N802
        _prune_old_audio()
        raw_length = self.headers.get("Content-Length", "0")
        if not re.fullmatch(r"[0-9]{1,9}", raw_length):
            self._send_json({"error": "Invalid request length."}, 400)
            return
        length = int(raw_length)
        limit = (
            int(MAX_AUDIO_UPLOAD_BYTES * 1.4) + 1024
            if self.path in ("/api/transcribe_upload","/desk/po")
            else MAX_JSON_BYTES
        )
        if length > limit:
            self._send_json({"ok": False, "error": "Request body exceeds allowed size limit."}, 413)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        except Exception:
            self._send_json({"ok": False, "error": "Invalid JSON body."}, 400)
            return

        if not isinstance(body, dict):
            self._send_json({"error": "JSON object required."}, 400)
            return
        sess = self._require_session(body)
        if sess is None:
            return

        if self.path.startswith("/desk/"):
            return self._business(sess,body)

        if self.path == "/api/verify":
            payload = body.get("proposed_action", {})
            if (not isinstance(payload, dict) or not isinstance(body.get("transcript"), str)
                    or len(body["transcript"]) > 1500
                    or any(type(body.get(k, False)) is not bool for k in ("use_live_llm", "use_prism"))
                    or any(v is not None and (type(v) not in (str, int, float) or len(str(v)) > 64) for v in payload.values())
                    or (payload.get("identifier") is not None and not isinstance(payload["identifier"], str))):
                self._send_json({"error": "Invalid instruction fields."}, 400)
                return
        if self.path == "/api/reset":
            with _LOCK:
                sess.store = SimulatedOrderStore()
                sess.pending_confirmation = None
                sess.pending_created_at = 0.0
                sess.pending_transcript = ""
                sess.receipts = []
            self._send_json(
                {
                    "ok": True,
                    "session_id": sess.session_id,
                    "state_version": sess.store.state_version,
                    "orders": _serialize_orders(sess.store),
                    "receipts": [],
                }
            )
            return

        if self.path == "/api/transcribe_upload":
            ok, status, msg = self._guard_live_api(2 if body.get("check_dictate") is True else 1)
            if not ok:
                self._send_json({"ok": False, "error": msg}, status)
                return
            b64_audio = str(body.get("audio_base64", ""))
            ext = re.sub(r"[^a-z0-9]", "", str(body.get("ext", "wav")).lower()) or "wav"
            lang = str(body.get("language_code", "")).strip() or None
            check_dictate = body.get("check_dictate") is True
            if not b64_audio:
                self._send_json({"ok": False, "error": "Missing audio_base64."}, 400)
                return
            try:
                audio_bytes = base64.b64decode(b64_audio, validate=True)
            except Exception:
                self._send_json({"ok": False, "error": "Invalid base64 audio payload."}, 400)
                return
            if len(audio_bytes) < 256:
                self._send_json({"ok": False, "error": "Recording is empty or too short. Please record again or type your instruction."}, 400)
                return
            if len(audio_bytes) > MAX_AUDIO_UPLOAD_BYTES:
                self._send_json({"ok": False, "error": "Audio exceeds 2 MB limit."}, 413)
                return

            if not valid_audio(audio_bytes, ext):
                self._send_json({"error": "Use non-silent PCM16 WAV or WebM Opus audio."}, 400)
                return
            tmp_path: Path | None = None
            with _LIVE_SEM:
                try:
                    cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
                    with tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False) as tf:
                        tf.write(audio_bytes)
                        tmp_path = Path(tf.name)
                    stt_cfg = SarvamConfig(
                        api_key=cfg.api_key,
                        stt_model=cfg.stt_model,
                        stt_mode="transcribe",
                        stt_language_code=lang,
                        timeout_seconds=cfg.timeout_seconds,
                        llm_model=cfg.llm_model,
                    )
                    stt = transcribe_file(tmp_path, stt_cfg)
                    dictate_info = None
                    if check_dictate:
                        try:
                            dc = compare_with_dictate(tmp_path, stt.transcript, cfg, language_code=lang)
                            dictate_info = {
                                "advisory_transcript": dc.advisory_transcript,
                                "normalized_agreement": dc.normalized_agreement,
                                "latency_ms": dc.latency_ms,
                                "note": dc.note,
                            }
                        except Exception:
                            dictate_info = {"error": "Advisory Dictate comparison unavailable."}
                    self._send_json(
                        {
                            "ok": True,
                            "source": "live_api",
                            "model": stt.model,
                            "transcript": stt.transcript,
                            "language_code": stt.language_code,
                            "latency_ms": stt.latency_ms,
                            "dictate_advisory": dictate_info,
                        }
                    )
                except Exception:
                    self._send_json({"ok": False, "error": "Live transcription failed."}, 502)
                finally:
                    if tmp_path is not None:
                        tmp_path.unlink(missing_ok=True)
            return

        if self.path == "/api/verify":
            transcript = str(body.get("transcript", ""))
            source = str(body.get("source", "synthetic_case"))
            use_live_llm = bool(body.get("use_live_llm", False))
            use_prism = bool(body.get("use_prism", False))
            intent_model = None
            intent_latency_ms = None
            prism_advisory = None

            if use_prism:
                ok, status, msg = self._guard_live_api()
                if ok:
                    with _LIVE_SEM:
                        try:
                            cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
                            pr = assess_ambiguity(transcript, cfg)
                            prism_advisory = {
                                "model": pr.model,
                                "latency_ms": pr.latency_ms,
                                "response": pr.raw_response,
                                "note": pr.note,
                            }
                        except Exception:
                            prism_advisory = {"error": "Advisory Prism assessment unavailable."}

            if use_live_llm:
                ok, status, msg = self._guard_live_api()
                if not ok:
                    self._send_json({"ok": False, "error": msg}, status)
                    return
                with _LIVE_SEM:
                    try:
                        cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
                        intent_res = extract_intent(transcript, cfg)
                        proposed = intent_res.proposed_action
                        intent_model = intent_res.model
                        intent_latency_ms = intent_res.latency_ms
                        source = "live_api"
                    except Exception:
                        self._send_json({"ok": False, "error": "Live intent extraction failed."}, 502)
                        return
            else:
                try:
                    proposed = _build_proposed(body.get("proposed_action") or {})
                except Exception as exc:
                    self._send_json({"ok": False, "error": f"Invalid proposed_action: {exc}"}, 400)
                    return

            with _LOCK:
                before = {k: v.status.value for k, v in sess.store.orders.items()}
                target = (proposed.identifier or "").strip().upper().replace("-", "")
                if proposed.quantity is not None and (not proposed.quantity.is_finite() or proposed.quantity.adjusted() > 8):
                    self._send_json({"error": "Invalid quantity."}, 400)
                    return
                start = describe(sess.store, target)
                copy = compare_copy(sess.store, proposed)
                po_violation = _check_po_constraint(proposed)
                result = run_text_pipeline(
                    transcript,
                    proposed_action=proposed,
                    store=sess.store,
                    session_id=sess.session_id,
                    source=source,
                    policy_block=po_violation,
                    require_confirmation=True,
                )
                findings = [
                    {"rule": f.rule, "status": f.status.value, "message": f.message}
                    for f in result.verification.findings
                ]
                sem_verdict = result.verification.semantic_verdict.value
                auth_decision = result.verification.decision.value
                exec_outcome = result.simulation.outcome.value
                summary = result.simulation.reason
                confirm_prompt = result.confirmation_prompt

                if po_violation:
                    findings.append({"rule": "document_ai_po_constraint", "status": "BLOCK", "message": po_violation})
                    # Keep semantic agreement separate from purchase-order policy.
                    auth_decision = "BLOCK"
                    exec_outcome = "NOT_EXECUTED"
                    summary = po_violation
                    confirm_prompt = f"Blocked by Document AI PO constraint: {po_violation}"
                    sess.pending_confirmation = None
                    sess.pending_created_at = 0.0
                    sess.pending_transcript = ""
                elif auth_decision == "CLARIFY" and sem_verdict == "VERIFIED" and proposed.action in {"cancel_order", "confirm_order", "update_quantity"} and target in sess.store.orders:
                    sess.challenge = secrets.token_urlsafe(24)
                    sess.pending_confirmation = sess.store.issue_confirmation(
                        proposed, session_id=sess.session_id, confirmed=True
                    )
                    sess.pending_created_at = time.monotonic()
                    sess.pending_transcript = transcript
                else:
                    sess.pending_confirmation = None
                    sess.pending_created_at = 0.0
                    sess.pending_transcript = ""

                after = {k: v.status.value for k, v in sess.store.orders.items()}
                receipt = _append_receipt(
                    sess,
                    proposed=proposed,
                    semantic_verdict=sem_verdict,
                    decision=auth_decision,
                    state_changed=result.simulation.state_changed and not po_violation,
                    summary=summary,
                    source=source,
                )
                receipt["comparison"] = {"before": start, "unchecked": describe(copy, target),
                                         "protected": describe(sess.store, target)}
                if not sess.pending_confirmation and auth_decision in ("BLOCK", "CLARIFY"):
                    receipt["summary"] = po_violation or next((f["message"] for f in findings if f["status"] == auth_decision), summary)
                pending_key = (
                    sess.challenge
                    if sess.pending_confirmation
                    else None
                )
                pending_ver = (
                    sess.pending_confirmation.state_version if sess.pending_confirmation else None
                )

            self._send_json(
                {
                    "ok": True,
                    "source": source,
                    "session_id": sess.session_id,
                    "transcript": transcript,
                    "intent_model": intent_model,
                    "intent_latency_ms": intent_latency_ms,
                    "proposed_action": {
                        "action": proposed.action,
                        "polarity": proposed.polarity.value,
                        "identifier": proposed.identifier,
                        "amount_inr": str(proposed.amount_inr) if proposed.amount_inr is not None else None,
                        "quantity": str(proposed.quantity) if proposed.quantity is not None else None,
                    },
                    "verification": {
                        "semantic_verdict": sem_verdict,
                        "authorization_decision": auth_decision,
                        "execution_outcome": exec_outcome,
                        "findings": findings,
                    },
                    "po_constraint_checked": True,
                    "po_violation": po_violation,
                    "prism_advisory": prism_advisory,
                    "confirmation_prompt": confirm_prompt,
                    "can_confirm": pending_key is not None,
                    "pending_binding_key": pending_key,
                    "pending_state_version": pending_ver,
                    "confirm_ttl_seconds": CONFIRM_TTL_SECONDS if pending_key else None,
                    "before_statuses": before,
                    "after_statuses": after,
                    "receipt": receipt,
                    "receipts": list(reversed(sess.receipts)),
                    "state_version": sess.store.state_version,
                    "state_changed": receipt["state_changed"],
                    "orders": _serialize_orders(sess.store),
                }
            )
            return

        if self.path == "/api/confirm":
            if type(body.get("confirmed")) is not bool:
                self._send_json({"ok": False, "error": "confirmed must be a boolean."}, 400)
                return
            if type(body.get("expected_state_version")) is not int:
                self._send_json({"ok": False, "error": "expected_state_version must be an integer."}, 400)
                return
            with _LOCK:
                conf = sess.pending_confirmation
                if conf is None:
                    self._send_json({"ok": False, "error": "No pending confirmation challenge."}, 400)
                    return

                if time.monotonic() - sess.pending_created_at > CONFIRM_TTL_SECONDS:
                    sess.pending_confirmation = None
                    sess.pending_created_at = 0.0
                    self._send_json({"ok": False, "error": "Confirmation challenge expired; re-verify action."}, 409)
                    return

                expected_key = sess.challenge
                supplied_key = str(body.get("binding_key", "")).strip()
                if supplied_key != expected_key:
                    self._send_json({"ok": False, "error": "Confirmation binding mismatch; action rejected."}, 409)
                    return

                supplied_ver = body.get("expected_state_version")
                if supplied_ver is None or int(supplied_ver) != sess.store.state_version:
                    sess.pending_confirmation = None
                    self._send_json({"ok": False, "error": "Stale confirmation (state version changed)."}, 409)
                    return

                confirmed = bool(body.get("confirmed", False))
                transcript = sess.pending_transcript
                # One-use: consume immediately before execution.
                sess.pending_confirmation = None
                sess.pending_created_at = 0.0
                sess.pending_transcript = ""

                if not confirmed:
                    receipt = _append_receipt(
                        sess,
                        proposed=conf.bound_action,
                        semantic_verdict="VERIFIED",
                        decision="NOT_EXECUTED",
                        state_changed=False,
                        summary="User declined confirmation; state preserved unchanged.",
                        source="user_declined",
                    )
                    self._send_json(
                        {
                            "ok": True,
                            "decision": "NOT_EXECUTED",
                            "reason": "User declined confirmation; state preserved unchanged.",
                            "receipt": receipt,
                            "receipts": list(reversed(sess.receipts)),
                            "state_version": sess.store.state_version,
                            "orders": _serialize_orders(sess.store),
                        }
                    )
                    return

                result = run_text_pipeline(
                    transcript,
                    proposed_action=conf.bound_action,
                    store=sess.store,
                    session_id=sess.session_id,
                    confirmation=conf,
                    require_confirmation=True,
                    policy_block=_check_po_constraint(conf.bound_action),
                    source="user_confirmed",
                )
                receipt = _append_receipt(
                    sess,
                    proposed=conf.bound_action,
                    semantic_verdict=result.verification.semantic_verdict.value,
                    decision=result.verification.decision.value,
                    state_changed=result.simulation.state_changed,
                    summary=result.simulation.reason,
                    source="user_confirmed",
                )

            self._send_json(
                {
                    "ok": True,
                    "decision": result.verification.decision.value,
                    "reason": result.simulation.reason,
                    "state_changed": result.simulation.state_changed,
                    "receipt": receipt,
                    "receipts": list(reversed(sess.receipts)),
                    "state_version": sess.store.state_version,
                    "orders": _serialize_orders(sess.store),
                }
            )
            return

        if self.path == "/api/enrich_confirmation":
            ok, status, msg = self._guard_live_api(2)
            if not ok:
                self._send_json({"ok": False, "error": msg}, status)
                return
            prompt = str(body.get("prompt", "")).strip()
            target_lang = str(body.get("target_language_code", "ta-IN"))
            if not prompt or len(prompt) > 500:
                self._send_json({"ok": False, "error": "Provide a prompt of up to 500 characters."}, 400)
                return
            with _LIVE_SEM:
                try:
                    cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
                    tr = translate_confirmation(prompt, cfg, target_language_code=target_lang)
                    spoken_text = checked_readback(prompt, tr, target_lang)
                    if not spoken_text:
                        if tr.ok and not tr.missing_tokens:
                            self._send_json({"ok": False, "error": "Unverified translation for comparison only. Action and polarity unchecked. No audio generated. " + tr.translated_text})
                        else:
                            self._send_json({"ok": False, "error": "Translation changed critical fields or was empty. No audio generated."}, 422)
                        return
                    spoken_lang = target_lang
                    out_wav = PRIVATE_AUDIO_DIR / f"inspector_confirm_{sess.session_id}.wav"
                    tts = synthesize_confirmation(
                        spoken_text, cfg, output_path=out_wav, language_code=spoken_lang
                    )
                    self._send_json(
                        {
                            "ok": True,
                            "translation": {
                                "model": tr.model,
                                "target_language_code": tr.target_language_code,
                                "translated_text": tr.translated_text,
                                "preserved_tokens": list(tr.preserved_tokens),
                                "missing_tokens": list(tr.missing_tokens),
                                "latency_ms": tr.latency_ms,
                            },
                            "tts": {
                                "model": tts.model,
                                "speaker": tts.speaker,
                                "language_code": tts.language_code,
                                "spoken_text": spoken_text,
                                "detected_format": tts.detected_format,
                                "latency_ms": tts.latency_ms,
                                "audio_url": f"/api/audio/{sess.session_id}",
                            },
                        }
                    )
                except Exception:
                    self._send_json({"ok": False, "error": "Confirmation translation/speech failed."}, 502)
            return

        self._send_json({"error": "Not found"}, 404)


def main() -> None:
    port = int(os.environ.get("PORT", "8765"))
    host = os.environ.get("HOST", "127.0.0.1")
    server = ThreadingHTTPServer((host, port), InspectorHandler)
    print(f"MeiSol Inspector running at http://{host}:{port} (demo_mode={DEMO_MODE}, session-isolated)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()

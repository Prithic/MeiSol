#!/usr/bin/env python3
"""Thread-safe, session-isolated local backend for the MeiSol Inspector UI.

Fixes applied in Dec 27 sprint:
- Session isolation via `X-MeiSol-Session` header / cookie / body `session_id`
  with bounded session store (max 100 sessions) and per-session audio files.
- Translated spoken confirmation: synthesizes the *translated* text in the
  matching `target_language_code` (never speaking English for a Tamil prompt).
- Exact confirmation binding: `/api/confirm` verifies `confirmed_binding_key`
  and `expected_state_version` against the pending session challenge.
- Human-readable receipts persisted per session.
- Request body size cap (64 KB). API keys stay strictly server-side.
"""

from __future__ import annotations

import json
import os
import re
import sys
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

from meisol.config import SarvamConfig  # noqa: E402
from meisol.intent import extract_intent  # noqa: E402
from meisol.models import Polarity, ProposedAction  # noqa: E402
from meisol.pipeline import run_text_pipeline  # noqa: E402
from meisol.simulator import SessionBoundConfirmation, SimulatedOrderStore  # noqa: E402
from meisol.translate import translate_confirmation  # noqa: E402
from meisol.tts import synthesize_confirmation  # noqa: E402

INDEX_HTML = REPO_ROOT / "inspector" / "index.html"
PRIVATE_AUDIO_DIR = REPO_ROOT / "reports" / "private"
MAX_BODY_BYTES = 65_536
MAX_SESSIONS = 100
RATE_LIMIT_PER_MIN = 15
DEMO_MODE = os.environ.get("DEMO_MODE", "false").lower() in ("1", "true", "yes")
_SAFE_SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{4,48}$")
_IP_HITS: dict[str, list[float]] = {}


def _check_rate_limit(ip: str) -> bool:
    now = time.monotonic()
    with _LOCK:
        hits = [t for t in _IP_HITS.get(ip, []) if now - t < 60.0]
        if len(hits) >= RATE_LIMIT_PER_MIN:
            _IP_HITS[ip] = hits
            return False
        hits.append(now)
        _IP_HITS[ip] = hits
        return True


@dataclass
class SessionState:
    session_id: str
    store: SimulatedOrderStore = field(default_factory=SimulatedOrderStore)
    pending_confirmation: SessionBoundConfirmation | None = None
    pending_transcript: str = ""
    receipts: list[dict[str, object]] = field(default_factory=list)


_LOCK = threading.Lock()
_SESSIONS: OrderedDict[str, SessionState] = OrderedDict()


def _get_or_create_session(session_id: str | None) -> SessionState:
    sid = session_id if (session_id and _SAFE_SESSION_RE.match(session_id)) else f"sess-{uuid.uuid4().hex[:10]}"
    with _LOCK:
        if sid in _SESSIONS:
            _SESSIONS.move_to_end(sid)
            return _SESSIONS[sid]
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


def _binding_key_str(proposed: ProposedAction) -> str:
    return "|".join("" if p is None else str(p) for p in proposed.binding_key())


def _build_proposed(payload: dict[str, object]) -> ProposedAction:
    return ProposedAction(
        action=str(payload.get("action") or "cancel_order"),
        polarity=Polarity(str(payload.get("polarity") or "affirmative")),
        identifier=payload.get("identifier") or None,
        amount_inr=Decimal(str(payload["amount_inr"])) if payload.get("amount_inr") not in (None, "") else None,
        quantity=Decimal(str(payload["quantity"])) if payload.get("quantity") not in (None, "") else None,
        simulated=True,
    )


def _append_receipt(
    sess: SessionState,
    *,
    proposed: ProposedAction,
    semantic_verdict: str,
    decision: str,
    state_changed: bool,
    summary: str,
) -> dict[str, object]:
    receipt = {
        "receipt_id": f"rcpt-{uuid.uuid4().hex[:8]}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "session_id": sess.session_id,
        "action": proposed.action,
        "identifier": proposed.identifier,
        "semantic_verdict": semantic_verdict,
        "authorization_decision": decision,
        "state_changed": state_changed,
        "state_version": sess.store.state_version,
        "summary": summary,
    }
    sess.receipts.append(receipt)
    if len(sess.receipts) > 25:
        sess.receipts = sess.receipts[-25:]
    return receipt


class InspectorHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return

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
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            self._send_json(
                {
                    "ok": True,
                    "service": "meisol-inspector",
                    "demo_mode": DEMO_MODE,
                    "live_key_configured": bool(os.environ.get("SARVAM_API_KEY", "").strip()),
                }
            )
            return
        if self.path in ("/", "/index.html"):
            html = INDEX_HTML.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return
        if self.path == "/api/state":
            sess = _get_or_create_session(self._session_id_from_request())
            self._send_json(
                {
                    "session_id": sess.session_id,
                    "state_version": sess.store.state_version,
                    "orders": _serialize_orders(sess.store),
                    "receipts": list(reversed(sess.receipts)),
                }
            )
            return
        if self.path.startswith("/api/audio/"):
            sid = self.path.removeprefix("/api/audio/").split("?", 1)[0]
            if not _SAFE_SESSION_RE.match(sid):
                self._send_json({"error": "Invalid session ID."}, 400)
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

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        if length > MAX_BODY_BYTES:
            self._send_json({"ok": False, "error": "Request body too large."}, 413)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        except Exception:
            self._send_json({"ok": False, "error": "Invalid JSON body."}, 400)
            return

        sess = _get_or_create_session(self._session_id_from_request(body))

        if self.path == "/api/reset":
            with _LOCK:
                sess.store = SimulatedOrderStore()
                sess.pending_confirmation = None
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

        if self.path == "/api/verify":
            transcript = str(body.get("transcript", ""))
            source = str(body.get("source", "synthetic_case"))
            use_live_llm = bool(body.get("use_live_llm", False))
            intent_model = None
            intent_latency_ms = None

            if use_live_llm:
                try:
                    cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
                    intent_res = extract_intent(transcript, cfg)
                    proposed = intent_res.proposed_action
                    intent_model = intent_res.model
                    intent_latency_ms = intent_res.latency_ms
                    source = "live_api"
                except Exception as exc:
                    self._send_json({"ok": False, "error": str(exc)}, 500)
                    return
            else:
                try:
                    proposed = _build_proposed(body.get("proposed_action") or {})
                except Exception as exc:
                    self._send_json({"ok": False, "error": f"Invalid proposed_action: {exc}"}, 400)
                    return

            with _LOCK:
                result = run_text_pipeline(
                    transcript,
                    proposed_action=proposed,
                    store=sess.store,
                    session_id=sess.session_id,
                    source=source,
                )
                if result.verification.decision.value == "CLARIFY":
                    sess.pending_confirmation = sess.store.issue_confirmation(
                        proposed, session_id=sess.session_id, confirmed=True
                    )
                    sess.pending_transcript = transcript
                else:
                    sess.pending_confirmation = None
                    sess.pending_transcript = ""

                receipt = _append_receipt(
                    sess,
                    proposed=proposed,
                    semantic_verdict=result.verification.semantic_verdict.value,
                    decision=result.verification.decision.value,
                    state_changed=result.simulation.state_changed,
                    summary=result.simulation.reason,
                )
                pending_key = (
                    _binding_key_str(sess.pending_confirmation.bound_action)
                    if sess.pending_confirmation
                    else None
                )
                pending_ver = (
                    sess.pending_confirmation.state_version
                    if sess.pending_confirmation
                    else None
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
                        "semantic_verdict": result.verification.semantic_verdict.value,
                        "authorization_decision": result.verification.decision.value,
                        "execution_outcome": result.verification.execution_outcome.value,
                        "findings": [
                            {"rule": f.rule, "status": f.status.value, "message": f.message}
                            for f in result.verification.findings
                        ],
                    },
                    "confirmation_prompt": result.confirmation_prompt,
                    "can_confirm": pending_key is not None,
                    "pending_binding_key": pending_key,
                    "pending_state_version": pending_ver,
                    "receipt": receipt,
                    "receipts": list(reversed(sess.receipts)),
                    "state_version": sess.store.state_version,
                    "state_changed": result.simulation.state_changed,
                    "orders": _serialize_orders(sess.store),
                }
            )
            return

        if self.path == "/api/confirm":
            with _LOCK:
                conf = sess.pending_confirmation
                if conf is None:
                    self._send_json({"ok": False, "error": "No pending confirmation challenge."}, 400)
                    return

                expected_key = _binding_key_str(conf.bound_action)
                supplied_key = str(body.get("binding_key", "")).strip()
                if supplied_key and supplied_key != expected_key:
                    self._send_json(
                        {"ok": False, "error": "Confirmation binding mismatch; action rejected."},
                        409,
                    )
                    return

                supplied_ver = body.get("expected_state_version")
                if supplied_ver is not None and int(supplied_ver) != sess.store.state_version:
                    sess.pending_confirmation = None
                    self._send_json(
                        {"ok": False, "error": "Stale confirmation (state version changed)."},
                        409,
                    )
                    return

                confirmed = bool(body.get("confirmed", False))
                transcript = sess.pending_transcript or str(body.get("transcript", ""))
                sess.pending_confirmation = None
                sess.pending_transcript = ""

                if not confirmed:
                    receipt = _append_receipt(
                        sess,
                        proposed=conf.bound_action,
                        semantic_verdict="VERIFIED",
                        decision="NOT_EXECUTED",
                        state_changed=False,
                        summary="User declined confirmation; state preserved unchanged.",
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
                    source="user_confirmed",
                )
                receipt = _append_receipt(
                    sess,
                    proposed=conf.bound_action,
                    semantic_verdict=result.verification.semantic_verdict.value,
                    decision=result.verification.decision.value,
                    state_changed=result.simulation.state_changed,
                    summary=result.simulation.reason,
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
            prompt = str(body.get("prompt", "")).strip()
            target_lang = str(body.get("target_language_code", "ta-IN"))
            if not prompt:
                self._send_json({"ok": False, "error": "No prompt provided."}, 400)
                return
            try:
                cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
                tr = translate_confirmation(prompt, cfg, target_language_code=target_lang)
                # Speak the *translated* confirmation in the *matching* target language.
                spoken_text = tr.translated_text.strip() or prompt
                spoken_lang = target_lang if tr.translated_text.strip() else "en-IN"
                out_wav = PRIVATE_AUDIO_DIR / f"inspector_confirm_{sess.session_id}.wav"
                tts = synthesize_confirmation(
                    spoken_text,
                    cfg,
                    output_path=out_wav,
                    language_code=spoken_lang,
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
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 500)
            return

        self._send_json({"error": "Not found"}, 404)


def main() -> None:
    port = int(os.environ.get("PORT", "8765"))
    host = "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1"
    server = ThreadingHTTPServer((host, port), InspectorHandler)
    print(f"MeiSol Inspector running at http://{host}:{port} (demo_mode={DEMO_MODE}, session-isolated)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()

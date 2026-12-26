#!/usr/bin/env python3
"""Lightweight local backend for the MeiSol Inspector UI.

Serves `inspector/index.html` and exposes local JSON endpoints without ever
sending `SARVAM_API_KEY` to the browser. All actions affect only the in-memory
fictional `SimulatedOrderStore`.
"""

from __future__ import annotations

import json
import sys
import uuid
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from meisol.config import SarvamConfig  # noqa: E402
from meisol.intent import extract_intent  # noqa: E402
from meisol.models import Polarity, ProposedAction  # noqa: E402
from meisol.pipeline import run_text_pipeline  # noqa: E402
from meisol.simulator import SimulatedOrderStore  # noqa: E402
from meisol.translate import translate_confirmation  # noqa: E402
from meisol.tts import synthesize_confirmation  # noqa: E402

INDEX_HTML = REPO_ROOT / "inspector" / "index.html"
PRIVATE_CONFIRM_WAV = REPO_ROOT / "reports" / "private" / "inspector_confirm.wav"

STORE = SimulatedOrderStore()
SESSION_ID = f"inspector-{uuid.uuid4().hex[:8]}"
PENDING_CONFIRMATION = None


def _serialize_orders() -> dict[str, dict[str, object]]:
    return {
        k: {
            "order_id": v.order_id,
            "status": v.status.value,
            "quantity": v.quantity,
            "amount_inr": v.amount_inr,
            "item": v.item,
        }
        for k, v in STORE.orders.items()
    }


def _build_proposed(payload: dict[str, object]) -> ProposedAction:
    return ProposedAction(
        action=str(payload.get("action") or "cancel_order"),
        polarity=Polarity(str(payload.get("polarity") or "affirmative")),
        identifier=payload.get("identifier") or None,
        amount_inr=Decimal(str(payload["amount_inr"])) if payload.get("amount_inr") not in (None, "") else None,
        quantity=Decimal(str(payload["quantity"])) if payload.get("quantity") not in (None, "") else None,
        simulated=True,
    )


class InspectorHandler(BaseHTTPRequestHandler):
    def _send_json(self, data: dict[str, object], status: int = 200) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        if self.path in ("/", "/index.html"):
            html = INDEX_HTML.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return
        if self.path == "/api/state":
            self._send_json(
                {
                    "session_id": SESSION_ID,
                    "state_version": STORE.state_version,
                    "orders": _serialize_orders(),
                }
            )
            return
        if self.path == "/api/audio":
            if PRIVATE_CONFIRM_WAV.is_file():
                audio = PRIVATE_CONFIRM_WAV.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(audio)))
                self.end_headers()
                self.wfile.write(audio)
                return
            self._send_json({"error": "No confirmation audio generated yet."}, 404)
            return
        self._send_json({"error": "Not found"}, 404)

    def do_POST(self) -> None:  # noqa: N802
        global PENDING_CONFIRMATION, STORE, SESSION_ID
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}

        if self.path == "/api/reset":
            STORE = SimulatedOrderStore()
            SESSION_ID = f"inspector-{uuid.uuid4().hex[:8]}"
            PENDING_CONFIRMATION = None
            self._send_json(
                {
                    "ok": True,
                    "session_id": SESSION_ID,
                    "state_version": STORE.state_version,
                    "orders": _serialize_orders(),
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
                proposed = _build_proposed(body.get("proposed_action") or {})

            result = run_text_pipeline(
                transcript,
                proposed_action=proposed,
                store=STORE,
                session_id=SESSION_ID,
                source=source,
            )
            PENDING_CONFIRMATION = (
                STORE.issue_confirmation(proposed, session_id=SESSION_ID, confirmed=True)
                if result.verification.decision.value == "CLARIFY"
                else None
            )
            self._send_json(
                {
                    "ok": True,
                    "source": source,
                    "session_id": SESSION_ID,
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
                    "can_confirm": PENDING_CONFIRMATION is not None,
                    "state_version": STORE.state_version,
                    "state_changed": result.simulation.state_changed,
                    "orders": _serialize_orders(),
                }
            )
            return

        if self.path == "/api/confirm":
            if PENDING_CONFIRMATION is None:
                self._send_json({"ok": False, "error": "No pending confirmation challenge."}, 400)
                return
            confirmed = bool(body.get("confirmed", False))
            transcript = str(body.get("transcript", ""))
            conf = PENDING_CONFIRMATION
            if not confirmed:
                PENDING_CONFIRMATION = None
                self._send_json(
                    {
                        "ok": True,
                        "decision": "NOT_EXECUTED",
                        "reason": "User declined confirmation; state preserved unchanged.",
                        "state_version": STORE.state_version,
                        "orders": _serialize_orders(),
                    }
                )
                return
            result = run_text_pipeline(
                transcript,
                proposed_action=conf.bound_action,
                store=STORE,
                session_id=SESSION_ID,
                confirmation=conf,
                source="user_confirmed",
            )
            PENDING_CONFIRMATION = None
            self._send_json(
                {
                    "ok": True,
                    "decision": result.verification.decision.value,
                    "reason": result.simulation.reason,
                    "state_changed": result.simulation.state_changed,
                    "state_version": STORE.state_version,
                    "orders": _serialize_orders(),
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
                tts = synthesize_confirmation(
                    prompt, cfg, output_path=PRIVATE_CONFIRM_WAV, language_code="en-IN"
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
                            "detected_format": tts.detected_format,
                            "latency_ms": tts.latency_ms,
                            "audio_url": "/api/audio",
                        },
                    }
                )
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 500)
            return

        self._send_json({"error": "Not found"}, 404)


def main() -> None:
    port = 8765
    server = HTTPServer(("127.0.0.1", port), InspectorHandler)
    print(f"MeiSol Inspector running at http://127.0.0.1:{port} (simulated orders only)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()

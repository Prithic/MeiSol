"""Automated HTTP production-acceptance suite for MeiSol Order Desk."""

from __future__ import annotations

import importlib.util
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest


def _start_server():
    spec = importlib.util.spec_from_file_location(
        "serve_inspector_acc",
        Path(__file__).resolve().parent.parent / "scripts" / "serve_inspector.py",
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["serve_inspector_acc"] = mod
    spec.loader.exec_module(mod)
    mod._SESSIONS.clear()
    mod._IP_HITS.clear()
    mod._GLOBAL_LIVE_CALLS = 0
    server = ThreadingHTTPServer(("127.0.0.1", 0), mod.InspectorHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}", mod


def _req(url: str, *, method: str = "GET", headers: dict | None = None, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdrs = dict(headers or {})
    if data is not None:
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def test_full_production_acceptance_matrix() -> None:
    server, base, mod = _start_server()
    try:
        # 1. Health & session generation
        st, h = _req(f"{base}/health")
        assert st == 200 and h["ok"] is True

        st, s_a = _req(f"{base}/api/session")
        st2, s_b = _req(f"{base}/api/session")
        assert st == 200 and st2 == 200
        hdr_a = {"X-MeiSol-Session": s_a["session_id"]}
        hdr_b = {"X-MeiSol-Session": s_b["session_id"]}
        assert s_a["session_id"] != s_b["session_id"]

        # 2. Negated instruction -> NO_ACTION, state unchanged
        st, neg = _req(
            f"{base}/api/verify",
            method="POST",
            headers=hdr_a,
            body={
                "transcript": "Don't cancel order B17.",
                "proposed_action": {"action": "cancel_order", "polarity": "negated", "identifier": "B17"},
            },
        )
        assert st == 200
        assert neg["verification"]["semantic_verdict"] == "VERIFIED"
        assert neg["verification"]["authorization_decision"] == "NO_ACTION"
        assert neg["orders"]["B17"]["status"] == "ACTIVE"

        # 3. Wrong identifier -> BLOCK
        st, bad_id = _req(
            f"{base}/api/verify",
            method="POST",
            headers=hdr_a,
            body={
                "transcript": "Cancel order B17.",
                "proposed_action": {"action": "cancel_order", "polarity": "affirmative", "identifier": "B70"},
            },
        )
        assert st == 200 and bad_id["verification"]["authorization_decision"] == "BLOCK"
        assert bad_id["orders"]["B70"]["status"] == "ACTIVE"

        # 4. Quantity exceeding Document AI PO (500 > 200) -> BLOCK
        st, po_blk = _req(
            f"{base}/api/verify",
            method="POST",
            headers=hdr_a,
            body={
                "transcript": "Update order B17 quantity to 500 pieces.",
                "proposed_action": {"action": "update_quantity", "polarity": "affirmative", "identifier": "B17", "quantity": "500"},
            },
        )
        assert st == 200 and po_blk["verification"]["authorization_decision"] == "BLOCK"
        assert "200" in (po_blk["po_violation"] or "")

        # 5. Ambiguous instruction -> CLARIFY
        st, ambig = _req(
            f"{base}/api/verify",
            method="POST",
            headers=hdr_a,
            body={
                "transcript": "Dispatch 3 or 30 boxes for order B17.",
                "proposed_action": {"action": "dispatch_order", "polarity": "affirmative", "identifier": "B17", "quantity": "3"},
            },
        )
        assert st == 200 and ambig["verification"]["authorization_decision"] == "CLARIFY"

        # 6. Expired confirmation -> 409
        sess_a = mod._SESSIONS[s_a["session_id"]]
        sess_a.pending_created_at = time.monotonic() - (mod.CONFIRM_TTL_SECONDS + 5)
        st, exp_resp = _req(
            f"{base}/api/confirm",
            method="POST",
            headers=hdr_a,
            body={
                "confirmed": True,
                "binding_key": ambig["pending_binding_key"],
                "expected_state_version": ambig["pending_state_version"],
            },
        )
        assert st == 409 and "expired" in exp_resp["error"].lower()

        # 7. Valid affirmative -> concurrent duplicate confirm (exactly ONE executes!)
        st, val = _req(
            f"{base}/api/verify",
            method="POST",
            headers=hdr_a,
            body={
                "transcript": "Cancel order B17.",
                "proposed_action": {"action": "cancel_order", "polarity": "affirmative", "identifier": "B17"},
            },
        )
        assert st == 200 and val["can_confirm"] is True
        results: list[int] = []
        lock = threading.Lock()

        def _fire() -> None:
            code, _ = _req(
                f"{base}/api/confirm",
                method="POST",
                headers=hdr_a,
                body={
                    "confirmed": True,
                    "binding_key": val["pending_binding_key"],
                    "expected_state_version": val["pending_state_version"],
                },
            )
            with lock:
                results.append(code)

        t1 = threading.Thread(target=_fire)
        t2 = threading.Thread(target=_fire)
        t1.start(); t2.start(); t1.join(); t2.join()
        assert sorted(results) == [200, 400]

        # 8. Cross-session isolation: Session B still sees B17 as ACTIVE
        st, state_a = _req(f"{base}/api/state", headers=hdr_a)
        st, state_b = _req(f"{base}/api/state", headers=hdr_b)
        assert state_a["orders"]["B17"]["status"] == "CANCELLED"
        assert state_b["orders"]["B17"]["status"] == "ACTIVE"

        # 9. Receipt export contains sanitized JSON
        st, exp_json = _req(f"{base}/api/receipts/export", headers=hdr_a)
        assert st == 200 and exp_json["confidential_data_included"] is False
        assert len(exp_json["receipts"]) >= 4

        # 10. API quota exhaustion produces usable 429 fallback
        mod._GLOBAL_LIVE_CALLS = mod.MAX_GLOBAL_LIVE_CALLS
        st, quota_resp = _req(
            f"{base}/api/verify",
            method="POST",
            headers=hdr_b,
            body={"transcript": "Cancel order B17.", "use_live_llm": True},
        )
        assert st == 429 and "budget" in quota_resp["error"].lower()
    finally:
        server.shutdown()
        server.server_close()

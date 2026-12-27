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

        assert not ambig["can_confirm"]
        _, ambig = _req(f"{base}/api/verify", method="POST", headers=hdr_a,
                        body={"transcript": "Cancel order B17.", "proposed_action":
                              {"action": "cancel_order", "polarity": "affirmative", "identifier": "B17"}})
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
        mod.DEMO_MODE = False
        mod._live_key_available = lambda: True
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

def test_po_block_never_mutates_order() -> None:
    server, base, mod = _start_server()
    try:
        _, session = _req(f"{base}/api/session")
        headers = {"X-MeiSol-Session": session["session_id"]}
        status, result = _req(
            f"{base}/api/verify", method="POST", headers=headers,
            body={"transcript": "Update order B17 quantity to 500 pieces.",
                  "proposed_action": {"action": "update_quantity", "polarity": "affirmative",
                                      "identifier": "B17", "quantity": "500"}},
        )
        assert status == 200 and result["verification"]["authorization_decision"] == "BLOCK"
        _, state = _req(f"{base}/api/state", headers=headers)
        assert state["orders"]["B17"]["quantity"] == 3
        assert state["state_version"] == 0
    finally:
        server.shutdown()
        server.server_close()

def test_issued_sessions_and_audio_isolation() -> None:
    server, base, mod = _start_server()
    try:
        _, a = _req(f"{base}/api/session")
        _, b = _req(f"{base}/api/session")
        forged = {"X-MeiSol-Session": "caller-chosen-token"}
        assert _req(f"{base}/api/state", headers=forged)[0] == 401
        assert _req(f"{base}/api/reset", method="POST", headers=forged, body={})[0] == 401
        assert "caller-chosen-token" not in mod._SESSIONS
        assert _req(f"{base}/api/audio/{a['session_id']}",
                    headers={"X-MeiSol-Session": b["session_id"]})[0] == 403
        assert _req(f"{base}/api/receipts/export")[0] == 401
    finally:
        server.shutdown()
        server.server_close()


def test_confirmation_requires_json_boolean() -> None:
    server, base, mod = _start_server()
    try:
        _, session = _req(f"{base}/api/session")
        headers = {"X-MeiSol-Session": session["session_id"]}
        _, result = _req(f"{base}/api/verify", method="POST", headers=headers,
                         body={"transcript": "Cancel order B17.",
                               "proposed_action": {"action": "cancel_order",
                                                   "polarity": "affirmative", "identifier": "B17"}})
        status, _ = _req(f"{base}/api/confirm", method="POST", headers=headers,
                         body={"confirmed": "false", "binding_key": result["pending_binding_key"],
                               "expected_state_version": result["pending_state_version"]})
        assert status == 400
        _, state = _req(f"{base}/api/state", headers=headers)
        assert state["orders"]["B17"]["status"] == "ACTIVE"
    finally:
        server.shutdown()
        server.server_close()


def test_live_budget_reservation_is_bounded() -> None:
    server, _, mod = _start_server()
    try:
        mod.MAX_GLOBAL_LIVE_CALLS = 2
        assert mod._consume_live_budget(2)
        assert not mod._consume_live_budget(1)
        assert mod._GLOBAL_LIVE_CALLS == 2
    finally:
        server.shutdown()
        server.server_close()

def test_paired_demo_and_authorized_quantity():
    server, base, mod = _start_server()
    try:
        _, session = _req(base + "/api/session")
        headers = {"X-MeiSol-Session": session["session_id"]}

        def post(route, **body):
            return _req(base + "/api/" + route, headers=headers, method="POST", body=body)

        _, flip = post("verify", transcript="Order B17 cancel pannadheenga.",
                       proposed_action=dict(action="cancel_order", polarity="affirmative", identifier="B17"))
        pair = flip["receipt"]["comparison"]
        assert "CANCELLED" in pair["unchecked"] and pair["before"] == pair["protected"]
        assert flip["receipt"]["authorization_decision"] == "BLOCK"
        update = dict(transcript="Update order B17 quantity to 15 pieces.",
                      proposed_action=dict(action="update_quantity", polarity="affirmative", identifier="B17", quantity="15"))
        _, first = post("verify", **update)
        _, second = post("verify", **update)
        assert second["can_confirm"] and second["orders"]["B17"]["quantity"] == 3
        assert post("confirm", confirmed=True, binding_key=first["pending_binding_key"], expected_state_version=0)[0] == 409
        status, done = post("confirm", confirmed=True, binding_key=second["pending_binding_key"], expected_state_version=0)
        assert status == 200 and done["orders"]["B17"]["quantity"] == 15 and done["state_version"] == 1
        assert done["orders"]["B70"]["quantity"] == 5
    finally:
        server.shutdown()
        server.server_close()

def test_business_dispatch_authorization_and_isolation():
    server, base, mod = _start_server()
    try:
        def session():
            return {"X-MeiSol-Session": _req(base + "/api/session")[1]["session_id"]}
        a, b = session(), session()

        def post(op, headers=a, **kwargs):
            return _req(base + "/desk/" + op, method="POST", headers=headers, body=kwargs)

        initial = post("state")[1]
        for phrase in ("Dispatch 161 pieces for B17", "Don't dispatch 10 pieces for B17",
                       "Dispatch 3 or 30 pieces for B17", "Dispatch 5 boxes for B17"):
            _, data = post("command", text=phrase)
            assert not data["review"] and data["orders"] == initial["orders"]
        phrase = "B17 order-la 15 pieces dispatch pannunga."
        token = post("command", text=phrase)[1]["review"]["token"]
        assert post("decision", b, token=token, approve=True)[0] == 400
        assert post("decision", token=token, approve="false")[0] == 400
        assert post("decision", token=token, approve=False)[1]["orders"] == initial["orders"]
        token = post("command", text=phrase)[1]["review"]["token"]
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(2) as pool:
            statuses = list(pool.map(lambda _: post("decision",token=token,approve=True)[0],range(2)))
        assert sorted(statuses) == [200,400]
        state = post("state")[1]
        assert state["orders"]["B17"]["sent"] == 55 and state["version"] == 1
        assert "145 pieces" in post("note",version=1)[1]["message"]
        assert post("state",b)[1]["orders"] == initial["orders"]
        assert not post("command",text="Dispatch 146 pieces for B17")[1]["review"]
        token = post("command",text=phrase)[1]["review"]["token"]
        mod.CONFIRM_TTL_SECONDS = -1
        assert post("decision",token=token,approve=True)[0] == 400
        assert post("state")[1]["orders"] == state["orders"]
    finally:
        server.shutdown()
        server.server_close()


def test_business_po_review_and_limit():
    from meisol.business import Desk, DeskError, validate_po
    desk = Desk()
    with pytest.raises(DeskError):
        validate_po(dict(order_id="C42",customer="Demo",authorized_quantity=1.5))
    po = validate_po(dict(order_id="C42",customer="Demo",authorized_quantity=30))
    review = desk.operate("po",dict(**po,origin="Test"),"test",120)["review"]
    assert "C42" not in desk.orders
    desk.operate("decision",dict(token=review["token"],approve=True),"test",120)
    assert desk.orders["C42"]["total"] == 30
    assert not desk.operate("command",{"text":"Dispatch 31 pieces for C42"},"test",120)["review"]
    assert desk.orders["C42"]["sent"] == 0

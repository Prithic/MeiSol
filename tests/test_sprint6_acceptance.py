"""Sprint 6 Phase 2: Critical failure acceptance scenarios with before/after ledger checks."""

from __future__ import annotations

import base64
import importlib.util
import json
import sys
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from pathlib import Path


def _start_server():
    spec = importlib.util.spec_from_file_location(
        "serve_inspector_s6",
        Path(__file__).resolve().parent.parent / "scripts" / "serve_inspector.py",
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["serve_inspector_s6"] = mod
    spec.loader.exec_module(mod)
    mod._SESSIONS.clear()
    mod._IP_HITS.clear()
    mod._GLOBAL_LIVE_CALLS = 0
    server = ThreadingHTTPServer(("127.0.0.1", 0), mod.InspectorHandler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{port}", mod


def _req(url: str, *, headers=None, body=None) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdrs = dict(headers or {})
    if data is not None:
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def test_sprint6_all_15_critical_failure_scenarios() -> None:
    server, base, mod = _start_server()
    try:
        hdr_a = {"X-MeiSol-Session": _req(f"{base}/api/session")[1]["session_id"]}
        hdr_b = {"X-MeiSol-Session": _req(f"{base}/api/session")[1]["session_id"]}

        def desk(op: str, hdr=hdr_a, **kw):
            return _req(f"{base}/desk/{op}", headers=hdr, body=kw)

        # Baseline B17: 200 ordered, 40 dispatched, 160 remaining.
        base_state = desk("state")[1]
        assert base_state["orders"]["B17"]["sent"] == 40
        assert base_state["orders"]["B17"]["total"] == 200

        # 8. Contextual follow-up WITHOUT established active order -> blocked, unchanged.
        _, r_no_ctx = desk("command", text="Athula 15 pieces dispatch pannunga.")
        assert r_no_ctx["review"] is None
        assert "no active order" in r_no_ctx["message"].lower()
        assert desk("state")[1]["orders"]["B17"]["sent"] == 40

        # Establish B17 context via single-order Tanglish query.
        _, r_q = desk("command", text="B17-la evlo pieces remaining irukku?")
        assert r_q["active_order"] == "B17"
        assert "160 pieces remaining" in r_q["message"]

        # 1. Contextual follow-up WITH established B17 context + explicit approval -> 40 -> 55.
        _, r_fu = desk("command", text="Athula 15 pieces dispatch pannunga.")
        assert r_fu["review"] is not None and r_fu["review"]["code"] == "B17" and r_fu["review"]["qty"] == 15
        assert desk("state")[1]["orders"]["B17"]["sent"] == 40  # unchanged before approval
        st, r_ok = desk("decision", token=r_fu["review"]["token"], approve=True)
        assert st == 200 and r_ok["orders"]["B17"]["sent"] == 55
        assert "145 pieces remaining" in r_ok["message"]

        # 2. Request for 500 pieces against 200-piece PO -> blocked, unchanged.
        _, r_500 = desk("command", text="Dispatch 500 pieces for B17.")
        assert r_500["review"] is None and "blocked" in r_500["message"].lower()
        assert desk("state")[1]["orders"]["B17"]["sent"] == 55

        # 3. Request for 161 pieces on fresh session B when 160 remain -> blocked, unchanged.
        _, r_161 = desk("command", hdr=hdr_b, text="Dispatch 161 pieces for B17.")
        assert r_161["review"] is None and "blocked" in r_161["message"].lower()
        assert desk("state", hdr=hdr_b)[1]["orders"]["B17"]["sent"] == 40

        # 4. Negated instruction -> blocked, unchanged.
        _, r_neg = desk("command", text="Don't dispatch order B17.")
        assert r_neg["review"] is None and "negative" in r_neg["message"].lower()
        assert desk("state")[1]["orders"]["B17"]["sent"] == 55

        # 5. Leading contrastive instruction: "Not 50, send 15." (uses active order B17) -> stages 15.
        _, r_con = desk("command", text="Not 50, send 15.")
        assert r_con["review"] is not None and r_con["review"]["code"] == "B17" and r_con["review"]["qty"] == 15
        assert desk("state")[1]["orders"]["B17"]["sent"] == 55  # still unchanged until approved

        # 15. User explicitly rejects proposed action -> unchanged.
        st, r_rej = desk("decision", token=r_con["review"]["token"], approve=False)
        assert st == 200 and "declined" in r_rej["message"].lower()
        assert desk("state")[1]["orders"]["B17"]["sent"] == 55

        # 6. Wrong order identifier -> unchanged.
        _, r_wrong = desk("command", text="Dispatch 10 pieces for Z99.")
        assert r_wrong["review"] is None and "not found" in r_wrong["message"].lower()

        # 7. Ambiguous quantity -> unchanged.
        _, r_ambig = desk("command", text="Dispatch 15 or 50 pieces for B17.")
        assert r_ambig["review"] is None and "multiple quantities" in r_ambig["message"].lower()

        # 10 & 11. Cross-session + concurrent duplicate approval -> only one executes.
        _, r_stage = desk("command", text="Dispatch 5 pieces for B17.")
        tok = r_stage["review"]["token"]
        assert desk("decision", hdr=hdr_b, token=tok, approve=True)[0] == 400
        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(lambda _: desk("decision", token=tok, approve=True)[0], range(2)))
        assert sorted(codes) == [200, 400]
        assert desk("state")[1]["orders"]["B17"]["sent"] == 60

        # 9. Stale confirmation after ledger mutation -> rejected.
        _, r_stale = desk("command", text="Dispatch 5 pieces for B17.")
        mod._SESSIONS[hdr_a["X-MeiSol-Session"]].desk.version += 1
        assert desk("decision", token=r_stale["review"]["token"], approve=True)[0] == 400
        assert desk("state")[1]["orders"]["B17"]["sent"] == 60

        # 12 & 13. Speech failure in offline mode never authorizes execution or mutates ledger.
        st_sp, _ = desk("speech", text="Order B17: 5 pieces dispatched.", lang="ta-IN")
        assert st_sp in (400, 503)
        assert desk("state")[1]["orders"]["B17"]["sent"] == 60

        # 14. Unsupported / corrupted PDF -> 400, unchanged.
        bad_pdf = base64.b64encode(b"NOT_A_PDF_FILE_CONTENT").decode()
        st_pdf, _ = desk("po", pdf=bad_pdf)
        assert st_pdf == 400
        assert desk("state")[1]["orders"]["B17"]["sent"] == 60
    finally:
        server.shutdown()
        server.server_close()

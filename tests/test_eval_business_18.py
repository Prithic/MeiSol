"""Regression test ensuring eval_business_18 records approval exceptions cleanly."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def _load_eval_module():
    path = REPO_ROOT / "scripts" / "eval_business_18.py"
    spec = importlib.util.spec_from_file_location("eval_business_18", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_score_records_approval_exception_without_crashing(monkeypatch):
    mod = _load_eval_module()
    from meisol.business import Desk

    original_operate = Desk.operate

    def boom_on_decision(self, op, body, sid, ttl):
        if op == "decision":
            raise RuntimeError("simulated stale approval failure")
        return original_operate(self, op, body, sid, ttl)

    monkeypatch.setattr(Desk, "operate", boom_on_decision)

    scenario = {
        "scenario_id": "ctx_dispatch",
        "requires_active_order": "B17",
        "prompt_text": "Athula 15 pieces dispatch pannunga",
        "expected_stages_review": True,
        "expected_code": "B17",
        "expected_qty": 15,
        "expected_message_contains": "145 pieces will remain",
    }
    row = mod.score(scenario, "Athula 15 pieces dispatch pannunga")

    assert row["approval_exception"] == "RuntimeError: simulated stale approval failure"
    assert row["authorization_correct"] is False
    assert row["ledger_correct"] is False
    assert row["ok"] is False

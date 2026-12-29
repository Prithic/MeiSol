"""Regression tests for persistent atomic live budget and 30-second 15-vs-50 demo."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def _load_server_module(name: str):
    path = REPO_ROOT / "scripts" / "serve_inspector.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_persistent_budget_survives_restart_and_enforces_limit(tmp_path, monkeypatch):
    budget_path = tmp_path / "live_budget.json"
    mod1 = _load_server_module("serve_inspector_budget_1")
    monkeypatch.setattr(mod1, "BUDGET_FILE", budget_path)
    monkeypatch.setattr(mod1, "MAX_GLOBAL_LIVE_CALLS", 3)
    monkeypatch.setattr(mod1, "_GLOBAL_LIVE_CALLS", 0)

    assert mod1._consume_live_budget(2) is True
    assert mod1._GLOBAL_LIVE_CALLS == 2

    # Simulate fresh process restart pointing to the same budget file
    mod2 = _load_server_module("serve_inspector_budget_2")
    monkeypatch.setattr(mod2, "BUDGET_FILE", budget_path)
    monkeypatch.setattr(mod2, "MAX_GLOBAL_LIVE_CALLS", 3)
    monkeypatch.setattr(mod2, "_GLOBAL_LIVE_CALLS", 0)

    assert mod2._consume_live_budget(2) is False  # would exceed 3
    assert mod2._consume_live_budget(1) is True   # exactly hits 3
    assert mod2._consume_live_budget(1) is False  # exhausted


def test_persistent_budget_fails_closed_on_corrupt_file(tmp_path, monkeypatch):
    budget_path = tmp_path / "corrupt_budget.json"
    budget_path.write_text("{not-valid-json", encoding="utf-8")

    mod = _load_server_module("serve_inspector_budget_corrupt")
    monkeypatch.setattr(mod, "BUDGET_FILE", budget_path)
    monkeypatch.setattr(mod, "MAX_GLOBAL_LIVE_CALLS", 10)

    assert mod._consume_live_budget(1) is False


def test_business_html_has_30s_simulated_15_vs_50_demo():
    html = (REPO_ROOT / "inspector" / "business.html").read_text(encoding="utf-8")
    assert "Try 15 vs 50 Demo" in html
    assert "Simulated fault — NOT live model output" in html
    assert "Review valid 15-pc dispatch" in html
    assert "Dispatch 15 pieces for B17, not 50" in html

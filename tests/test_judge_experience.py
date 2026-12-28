"""Targeted regression tests for judge experience & controlled live-mode gate."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def _load_server_module():
    path = REPO_ROOT / "scripts" / "serve_inspector.py"
    spec = importlib.util.spec_from_file_location("serve_inspector_judge_test", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_live_token_gate_fails_closed_when_required(monkeypatch):
    mod = _load_server_module()
    monkeypatch.setattr(mod, "DEMO_MODE", False)
    monkeypatch.setattr(mod, "_live_key_available", lambda: True)
    monkeypatch.setattr(mod, "REQUIRE_LIVE_TOKEN", True)
    monkeypatch.setattr(mod, "LIVE_ACCESS_TOKEN", "")
    monkeypatch.setattr(mod, "_check_rate_limit", lambda _ip: True)
    monkeypatch.setattr(mod, "_consume_live_budget", lambda _c: True)

    class DummyHandler:
        headers = {}
        def _client_ip(self):
            return "127.0.0.1"

    ok, status, msg = mod.InspectorHandler._guard_live_api(DummyHandler())
    assert ok is False
    assert status == 503
    assert "not configured" in msg.lower()


def test_live_token_gate_rejects_missing_or_wrong_token(monkeypatch):
    mod = _load_server_module()
    monkeypatch.setattr(mod, "DEMO_MODE", False)
    monkeypatch.setattr(mod, "_live_key_available", lambda: True)
    monkeypatch.setattr(mod, "REQUIRE_LIVE_TOKEN", True)
    monkeypatch.setattr(mod, "LIVE_ACCESS_TOKEN", "secret-live-token-xyz")
    monkeypatch.setattr(mod, "_check_rate_limit", lambda _ip: True)
    monkeypatch.setattr(mod, "_consume_live_budget", lambda _c: True)

    class BadHandler:
        headers = {"X-MeiSol-Live-Token": "wrong"}
        def _client_ip(self):
            return "127.0.0.1"

    class GoodHandler:
        headers = {"X-MeiSol-Live-Token": "secret-live-token-xyz"}
        def _client_ip(self):
            return "127.0.0.1"

    ok, status, msg = mod.InspectorHandler._guard_live_api(BadHandler())
    assert ok is False
    assert status == 403
    assert "authorization" in msg.lower()

    ok_good, status_good, _ = mod.InspectorHandler._guard_live_api(GoodHandler())
    assert ok_good is True
    assert status_good == 200


def test_business_html_has_interactive_demo_guided_flow_and_evidence_panel():
    html = (REPO_ROOT / "inspector" / "business.html").read_text(encoding="utf-8")
    assert "Interactive Demo · No live API calls" in html
    assert "Guided verification flow" in html
    assert "Origin-Separated Evidence" in html
    assert "Public Sarvam Models" in html
    assert "MeiSol App Defects" in html
    assert "Early-Access Research" in html
    assert "not model bugs" in html

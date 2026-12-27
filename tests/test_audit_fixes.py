"""Targeted regression tests for Sprint 9 release-candidate audit defects."""

import base64
import importlib.util
import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path


def test_empty_or_tiny_audio_upload_rejected_before_upstream() -> None:
    spec = importlib.util.spec_from_file_location(
        "serve_inspector_audit",
        Path(__file__).resolve().parent.parent / "scripts" / "serve_inspector.py",
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["serve_inspector_audit"] = mod
    spec.loader.exec_module(mod)
    mod.DEMO_MODE = False
    mod._live_key_available = lambda: True

    server = ThreadingHTTPServer(("127.0.0.1", 0), mod.InspectorHandler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    try:
        sid = json.loads(urllib.request.urlopen(f"{base}/api/session", timeout=5).read().decode())["session_id"]
        tiny_b64 = base64.b64encode(b"tiny").decode()
        req = urllib.request.Request(
            f"{base}/api/transcribe_upload",
            data=json.dumps({"audio_base64": tiny_b64, "ext": "wav"}).encode(),
            headers={"Content-Type": "application/json", "X-MeiSol-Session": sid},
            method="POST",
        )
        try:
            urllib.request.urlopen(req, timeout=5)
            raise AssertionError("Expected HTTP 400 for tiny audio payload")
        except urllib.error.HTTPError as err:
            assert err.code == 400
            body = json.loads(err.read().decode())
            assert "empty or too short" in body["error"].lower()
    finally:
        server.shutdown()
        server.server_close()

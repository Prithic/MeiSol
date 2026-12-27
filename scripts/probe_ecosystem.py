#!/usr/bin/env python3
"""Live probe for Dictate advisory comparison and Document AI capabilities."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from sarvamai import SarvamAI  # noqa: E402

from meisol.config import SarvamConfig  # noqa: E402
from meisol.doc_dictate import compare_with_dictate  # noqa: E402


def main() -> int:
    cfg = SarvamConfig.from_env(dotenv_path=REPO_ROOT / ".env")
    out: dict[str, object] = {}

    sample_wav = REPO_ROOT / "recordings" / "private" / "sample.wav"
    if sample_wav.is_file():
        try:
            dc = compare_with_dictate(
                sample_wav, "Don't cancel order B17.", cfg, language_code="en-IN"
            )
            out["dictate"] = {
                "ok": dc.ok,
                "primary_transcript": dc.primary_transcript,
                "advisory_transcript": dc.advisory_transcript,
                "normalized_agreement": dc.normalized_agreement,
                "latency_ms": dc.latency_ms,
                "note": dc.note,
            }
        except Exception as exc:
            out["dictate"] = {
                "ok": False,
                "error_type": type(exc).__name__,
                "status_code": getattr(exc, "status_code", None),
                "error": str(exc)[:300],
            }

    try:
        client = SarvamAI(api_subscription_key=cfg.api_key, timeout=cfg.timeout_seconds)
        caps = client.doc_ai.get_capabilities()
        dumped = caps.model_dump() if hasattr(caps, "model_dump") else str(caps)
        out["doc_ai_capabilities"] = {
            "ok": True,
            "summary_keys": list(dumped.keys()) if isinstance(dumped, dict) else [],
        }
    except Exception as exc:
        out["doc_ai_capabilities"] = {
            "ok": False,
            "error_type": type(exc).__name__,
            "status_code": getattr(exc, "status_code", None),
            "error": str(exc)[:300],
        }

    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

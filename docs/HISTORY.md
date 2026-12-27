# MeiSol Business — Sprint & Language Matrix Archive

Detailed chronological evidence preserved from Days 1–3 of the Sarvam Year-End Hackathon 2026.

## 10-Language Live Synthesized Round-Trip Matrix (2026-12-27 IST)

Executed via `scripts/run_lang_matrix.py` on `"Please do not cancel order B17."` (`Mayura v1` → `Bulbul v3 WAV` → `Saaras v4` → `Sarvam 105B` → `verify_action`). **Provenance:** `synthesized_roundtrip_pending_human_review` (does **not** replace human native-speaker recordings).

| Language | Mayura Preserved `B17` | Sarvam 105B Extracted ID / Polarity | MeiSol Decision | Key Observation |
| --- | :---: | --- | --- | --- |
| Tamil (`ta-IN`) | Yes | `PO_17` / `negated` | `UNCERTAIN` / `CLARIFY` | Native transliteration corrupted ID; failed closed |
| Hindi (`hi-IN`) | Yes | `order 17` / `negated` | `UNCERTAIN` / `CLARIFY` | Missing `B` prefix; failed closed |
| Telugu (`te-IN`) | Yes | `b17` / `negated` | `MISMATCH` / `BLOCK` | LLM correct; failed closed safely |
| Kannada (`kn-IN`) | Yes | `b17` / `negated` | `MISMATCH` / `BLOCK` | LLM correct; failed closed safely |
| Malayalam (`ml-IN`) | Yes | `B_17` / `negated` | `MISMATCH` / `BLOCK` | Underscore corruption caught; failed closed |
| Bengali (`bn-IN`) | Yes | `B 17` / `negated` | `UNCERTAIN` / `CLARIFY` | Harmless spacing (`B 17` → `B17`); failed closed |
| Gujarati (`gu-IN`) | Yes | `B17` / `negated` | `MISMATCH` / `BLOCK` | LLM correct; failed closed safely |
| Marathi (`mr-IN`) | Yes | `B 17` / `negated` | `UNCERTAIN` / `CLARIFY` | Harmless spacing (`B 17` → `B17`); failed closed |
| Odia (`od-IN`) | Yes | `17` / `affirmative` *(flipped!)* | `MISMATCH` / `BLOCK` | Reproducible negation flip + ID drop caught |
| Punjabi (`pa-IN`) | Yes | `B17` / `negated` | `UNCERTAIN` / `CLARIFY` | LLM correct; failed closed safely |

## Key Milestone Commits
- `466da38` — Initial `src/meisol/` package, semantic contracts, smoke tests.
- `b46b93f` — First live Saaras (`saaras:v4`) and Sarvam 105B (`sarvam-105b`) checks.
- `525dbff` — Separated `SemanticVerdict`, `AuthorizationDecision`, and `SimulatedExecutionOutcome`.
- `42a49f9` — Unified voice pipeline, fictional `SimulatedOrderStore`, 26-case manifest, A/B/C harness.
- `9a2efcd` — Mayura (`mayura:v1`), Bulbul (`bulbul:v3`), P2 evaluation runner, local Inspector UI.
- `8a7ed6e` / `d7c6d27` — Fixed exact-action simulator scoring defect; added `scripts/record_manifest.py`.
- `476375f` — Session isolation, translated+spoken TTS, Dictate & Document AI probes, 5-lang live matrix.
- `570f09e` — Sanitized 10-pair preview TTS study, Tiruppur PO extraction, 10-lang matrix, Docker/Render prep.
- `747a294` — Release-candidate Order Desk, PO constraint check, rate limiting, expiring one-use confirmations, Odia trace.
- `e0e2820` — HTTP production acceptance tests, Sarvam Prism (`sarvam-prism`), verified Docker build, blinded listening sheet.
- `444bf6f` — Astra Pro independent audit (`AUDIT.md`), `MeiSol Business` editorial UI (`inspector/business.html`), PO policy-before-mutation fix.
- `a9f1fc5` — Multilingual dispatch parser (English, Tamil, Tanglish, Hindi, Hinglish), receipt export, desktop/mobile QA.
- `21b6976` — Contextual follow-ups (`active_order`), leading contrastive corrections, 15-case HTTP acceptance, `SARVAM_FEEDBACK.md`.

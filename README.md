# MeiSol Business (மெய்ச்சொல்)

**Your business, in your language.**

Built by **Team CODEVERSE** for the **Sarvam AI Year-End Hackathon 2026** (**Beta Testers** track).

- **Live Demo (offline safe mode):** [https://meisol-inspector.onrender.com/](https://meisol-inspector.onrender.com/)
- **Repository:** [https://github.com/Prithic/MeiSol](https://github.com/Prithic/MeiSol)
- **Status:** `131` passing automated tests · Headless Edge desktop & mobile QA passed · `DEMO_MODE=true` live on Render · No real transactions or external messages are ever sent.

---

## The Problem & Solution

Speech recognition and language models can preserve the gist of an utterance while silently altering a critical field: **negation**, **order identifier**, **quantity**, or **amount**. One dropped word turns *"B17 order cancel pannadheenga"* (do not cancel B17) into an unintended cancellation.

**MeiSol Business** is a fictional Tiruppur textile order-and-dispatch desk that puts **deterministic semantic contracts, purchase-order limits, and explicit session-bound human approval** between speech/LLM proposals and any ledger change.

| Live Order Desk (Desktop) | Mobile View (390×844) |
| :---: | :---: |
| ![MeiSol Business Desktop](reports/screenshots/business.png) | ![MeiSol Business Mobile](reports/screenshots/business-mobile.png) |

---

## 60-Second Judge Walkthrough

Open [https://meisol-inspector.onrender.com/](https://meisol-inspector.onrender.com/) (every action is fictional and isolated per session):

1. Click **B17 remaining?** → shows `"Order B17 (MeiSol Demo Retail): 40 of 200 dispatched, 160 pieces remaining."` and sets active context `B17`.
2. Click **Follow-up: dispatch 15** (`"Athula 15 pieces dispatch pannunga"`) → shows a **Verified Voice Receipt** (`40 → 55`, `145` remaining) awaiting explicit approval. Ledger stays at `40/200`.
3. Click **Approve dispatch** → ledger updates atomically to `55/200` (`Receipt #1`), and **Buyer voice note** generates a preview-only update (never sent externally).
4. Click **Block negation (Tamil)** (`"B17 ஆர்டர் அனுப்பாதீங்க"`) → blocked immediately (`No dispatch. The instruction was negative.`).
5. Click **Test 200-pc limit** (`"Dispatch 500 pieces for B17"`) → blocked with zero ledger mutation.
6. Click **Export JSON** to download the sanitized receipt trail, or open **Under the Hood** to explore the paired comparison lab (`/lab`).

---

## Verified Voice Receipt & Architecture

Every mutation passes through three separated stages:

1. **Semantic consistency** (`VERIFIED` / `MISMATCH` / `UNCERTAIN`) — checks action type, polarity, normalized IDs, Indian monetary values, quantities, contrastive corrections (`"Not 50, send 15"`), and PO limits.
2. **Authorization policy** (`ALLOW` / `CLARIFY` / `BLOCK` / `NO_ACTION`) — a verified negated intent returns `NO_ACTION` and **never** authorizes execution; sensitive actions require an expiring, one-use, session-bound confirmation token.
3. **Simulated execution** (`SIMULATED_EXECUTED` / `SIMULATED_NO_ACTION` / `NOT_EXECUTED`) — updates the session-local ledger only after policy and approval succeed.

**Important architecture distinction:**
- **Live Order Desk (`/`):** Uses deterministic multilingual parsing (`src/meisol/business.py`) for predictable dispatch safety in both offline demo mode and live mode. In live local mode (`DEMO_MODE=false`), audio goes to **Saaras**, PDFs go to **Document AI**, and spoken receipts/buyer notes use **Mayura** + **Bulbul** (with token-preservation checks).
- **Under the Hood Lab (`/lab`):** Exposes the **Sarvam 105B** structured intent proposal path, **Sarvam Prism** advisory ambiguity scoring, and paired comparison view against a disposable copy.

---

## Sarvam Integration Matrix (`sarvamai 0.1.52`)

| Product | Model / Method | Role in MeiSol | Verification Status |
| --- | --- | --- | --- |
| **Saaras** | `saaras:v4` | Speech-to-text transcription | Live verified (`en-IN` human sample + 10-language round-trips) |
| **Sarvam 105B** | `sarvam-105b` | Structured intent proposal (`/lab` & pipeline) | Live verified (`cancel_order` / `negated` / `B17`; caught Odia flip) |
| **Mayura** | `mayura:v1` | Cross-language confirmation + token check | Live verified (`ta-IN`, `hi-IN`, `te-IN`, `kn-IN`, `ml-IN`, `bn-IN`, `gu-IN`, `mr-IN`, `od-IN`, `pa-IN`) |
| **Bulbul** | `bulbul:v3` | Public spoken confirmation WAV | Live verified (magic-byte verified `wav`) |
| **Dictate** | `client.dictate.transcribe` | Advisory independent STT cross-check | Live verified on `sample.wav` |
| **Document AI** | `client.doc_ai.extract` | Fictional PO PDF extraction | Live verified on **two** PDFs: `tiruppur_po_B17.pdf` (`B17`, `200`) & `madurai_po_B88.pdf` (`B88`, `350`) |
| **Sarvam Prism** | `sarvam-prism` (`decisions`) | Advisory ambiguity score (`is_ambiguous: 0.9711`) | Live verified |
| **Sarvam's latest TTS model** | *(withheld — private beta)* | Beta Testers spoken-receipt research | Live verified privately (sanitized aggregate findings only) |

---

## Research Summary & Honest Limitations

### Experiment A — Paired Public vs Preview TTS Study (10 pairs, sanitized)
Synthesized round-trip across `en-IN`, `ta-IN`, `hi-IN`, `te-IN`, and `kn-IN` (ID `B17`, quantities `15` vs `50`, negation). Private model IDs, endpoints, speaker IDs, and audio are excluded.

| Metric | `bulbul:v3` | Sarvam's latest TTS model |
| --- | ---: | ---: |
| Success / Valid WAV / Warnings | 10/10 · 10/10 · 0 | 10/10 · 10/10 · 0 |
| Mean / Median latency | 1833.1 ms / 1389.3 ms | **1169.5 ms / 881.0 ms** |
| Saaras round-trip digit fidelity | 9/10 | **10/10** |

*Caveat: Automated Saaras digit fidelity measures number transcription only — not human comprehension or perceived warning tone. Experiment B (8 matched neutral-vs-expressive pairs) and consented human-speech collection are prepared in [docs/HUMAN_SPEECH_PROTOCOL.md](docs/HUMAN_SPEECH_PROTOCOL.md); zero participant results have been fabricated.*

### Controlled Policy Benchmark (40 supported synthetic/injected cases, oracle simulation)
- **Unprotected:** `21` unsafe executions · `9` correct completions · `0` prompts
- **Conventional confirm-all:** `0` unsafe · `9` correct completions · `40` prompts
- **MeiSol contracts + risk confirm:** `0` unsafe · `8` correct completions · `14` prompts

*Note: Uses idealized oracle approvals on synthetic/injected faults; does not establish real-world human error rates or superiority.*

### Reproducible Provider Findings
In a controlled **2/2-trial ablation** on Odia (`od-IN`), `sarvam-105b` extracted `negated` / `B17` from Mayura's mixed-script text, but flipped to `affirmative` / `17` on Saaras's pure-Odia transcript. MeiSol blocked both unsafe proposals. See [SARVAM_FEEDBACK.md](SARVAM_FEEDBACK.md) for details.

---

## Run Locally & Test

```bash
python -m pip install -e ".[dev]"
python -m pytest -q                # 131 passing tests
python scripts/serve_inspector.py  # http://127.0.0.1:8765 (offline safe mode)
```

Live local testing requires `DEMO_MODE=false` and a server-only `SARVAM_API_KEY` inside git-ignored `local.env` or `.env`. Never commit credentials, private preview identifiers, or raw recordings.

---

## Supporting Documentation
- [AUDIT.md](AUDIT.md) — Independent engineering & security audit
- [STRATEGY.md](STRATEGY.md) — Product positioning & competitive analysis
- [DEMO.md](DEMO.md) — 15s and 80s judge walkthrough scripts
- [SARVAM_FEEDBACK.md](SARVAM_FEEDBACK.md) — Sanitized reproducible API feedback
- [docs/HUMAN_SPEECH_PROTOCOL.md](docs/HUMAN_SPEECH_PROTOCOL.md) — Consented recording & blinded listening workflow
- [docs/HISTORY.md](docs/HISTORY.md) — 10-language matrix & milestone commit archive

*Created by [Prithic](https://github.com/Prithic) (Team CODEVERSE). **MeiSol** combines the Tamil roots **மெய்** (truth) and **சொல்** (word/speech).*

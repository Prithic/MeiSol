# MeiSol Business (மெய்ச்சொல்)

**Your business, in your language.**

Built by **Team CODEVERSE** for the **Sarvam AI Year-End Hackathon 2026** (**Beta Testers** track).

- **Live Demo (offline safe mode):** [https://meisol-inspector.onrender.com/](https://meisol-inspector.onrender.com/)
- **Repository:** [https://github.com/Prithic/MeiSol](https://github.com/Prithic/MeiSol)
- **Active PR / Release Candidate:** [PR #1](https://github.com/Prithic/MeiSol/pull/1) (`4ebe17c`, CI passing — awaiting owner merge)
- **Demo Video (90s):** Exported locally at `reports/private/demo/meisol_day3_demo_90s.mp4` *(pending owner review & upload)*
- **Status:** `135` passing tests · Headless Edge desktop & mobile QA passed · `DEMO_MODE=true` live on Render · No real transactions or external messages are ever sent.

---

## The Problem

Indian small-business dispatch desks (such as Tiruppur textile units) handle fast voice instructions across Tamil, Tanglish, Hindi, and English. Speech recognition and language models can preserve the gist of an instruction while silently altering a **critical field**:

- **Negation:** *"B17 order cancel pannadheenga"* (do not cancel B17) → dropped negative cancels the order.
- **Order ID:** `B17` → `PO_17`, `order 17`, `B_17`, or `17`.
- **Quantity / Amount:** `15` vs `50`, or `161` against `160` remaining on a `200`-piece purchase order.

**MeiSol Business** puts **deterministic semantic contracts, purchase-order limits, and explicit session-bound human approval** between speech/LLM proposals and any ledger change.

| Live Order Desk (Desktop) | Mobile View (390×844) |
| :---: | :---: |
| ![MeiSol Business Desktop](reports/screenshots/business.png) | ![MeiSol Business Mobile](reports/screenshots/business-mobile.png) |

---

## Product Capabilities & 60-Second Judge Walkthrough

Open [https://meisol-inspector.onrender.com/](https://meisol-inspector.onrender.com/) (all orders are fictional and isolated per browser session):

1. **B17 remaining?** → returns `"Order B17 (MeiSol Demo Retail): 40 of 200 dispatched, 160 pieces remaining."` and sets active context `B17`.
2. **Follow-up: dispatch 15** (`"Athula 15 pieces dispatch pannunga"`) → produces a **Verified Voice Receipt** (`40 → 55`, `145` remaining) awaiting explicit approval. Ledger stays at `40/200`.
3. **Approve dispatch** → updates the ledger atomically to `55/200` (`Receipt #1`), updates the real-session KPI strip, and enables a preview-only **Buyer voice note** (never sent externally).
4. **Block negation (Tamil)** (`"B17 ஆர்டர் அனுப்பாதீங்க"`) → blocked immediately (`No dispatch. The instruction was negative.`).
5. **Test 200-pc limit** (`"Dispatch 500 pieces for B17"`) → blocked before mutation; ledger remains unchanged.
6. **Export JSON** downloads the sanitized receipt trail. **Under the Hood** (`/lab`) exposes the paired comparison lab with **Sarvam 105B** and **Sarvam Prism**.

---

## Architecture: Live Mode vs. Offline Demo Mode

```mermaid
flowchart LR
    U["Operator Voice / Text / PDF"] --> A["Saaras v4 STT<br/>(live mode) / typed or preset (demo)"]
    U --> D["Document AI<br/>(live PO extraction) / cached fixture (demo)"]
    A --> P["Multilingual Parser<br/>(src/meisol/business.py)"]
    A --> L["Lab: Sarvam 105B + Prism<br/>(/lab comparison)"]
    D --> C["Deterministic Semantic Contracts<br/>+ PO Limit Check"]
    P --> C
    L --> C
    C --> V{"1. Semantic Verdict<br/>VERIFIED | MISMATCH | UNCERTAIN"}
    V --> G{"2. Auth Policy<br/>ALLOW | CLARIFY | BLOCK | NO_ACTION"}
    G --> H["Verified Voice Receipt<br/>Mayura + Bulbul TTS (live) / browser (demo)"]
    H --> E{"3. Human Approval<br/>one-use, session-bound token"}
    E -- Approved --> S["Simulated Order Ledger<br/>Atomic update + Receipt JSON"]
    E -- Rejected / Blocked / Expired --> N["State Unchanged"]
```

- **Public Demo Mode (`DEMO_MODE=true`):** Runs entirely offline on Render with zero live API credentials, bounded sample fixtures, and browser speech synthesis fallback.
- **Local Live Mode (`DEMO_MODE=false`):** Routes real microphone audio to **Saaras (`saaras:v4`)**, PDFs to **Document AI**, translations to **Mayura (`mayura:v1`)**, and spoken receipts to **Bulbul (`bulbul:v3`)**. Global call budgets, `< 256`-byte empty-audio guards, and server-side keys remain enforced.

---

## Sarvam Integration Matrix (`sarvamai 0.1.54a1`)

**7 public products live-verified + 1 private beta TTS model verified separately = 8 genuine live integrations.** Four additional products were audited honestly and are not claimed as integrated.

| # | Official Product | Status | Implementation Location | Evidence / Value |
| --- | --- | --- | --- | --- |
| 1 | **Saaras** (`saaras:v4`) | **Live verified** | `src/meisol/saaras.py`, `src/meisol/config.py`, `scripts/eval_indicvoices_ta.py` | English human sample, 10-language round-trips, and 10-clip IndicVoices Tamil benchmark |
| 2 | **Bulbul** (`bulbul:v3`) | **Live verified** | `src/meisol/tts.py` | Magic-byte verified WAV spoken confirmation receipts & Experiment A baseline |
| 3 | **Mayura** (`mayura:v1`) | **Live verified** | `src/meisol/translate.py` | Cross-language confirmation read-back across 10 Indian languages with token checks |
| 4 | **Sarvam 105B** (`sarvam-105b`) | **Live verified** | `src/meisol/intent.py`, `src/meisol/config.py` | Structured intent proposal (`/lab` & pipeline); reproduced Odia negation flip |
| 5 | **Document AI** (`doc_ai`) | **Live verified** | `src/meisol/business.py`, `scripts/run_doc_ai_po.py` | Extracted two fictional PO PDFs: `tiruppur_po_B17.pdf` (`200`) & `madurai_po_B88.pdf` (`350`) |
| 6 | **Dictate** (`dictate`) | **Live verified** | `src/meisol/doc_dictate.py`, `scripts/probe_ecosystem.py` | Advisory independent STT cross-check (agreement never authorizes execution) |
| 7 | **Sarvam Prism** (`sarvam-prism`) | **Live verified** | `src/meisol/prism.py` | Advisory ambiguity scoring (`client.decisions.create`, e.g., `is_ambiguous: 0.9711`) |
| — | **Sarvam's latest TTS model** *(private beta)* | **Live verified (private)** | `src/meisol/config.py`, `scripts/smoke_preview_tts.py`, `scripts/run_preview_tts_study.py` | Kept separate from public count; sanitized aggregate findings only |
| 8 | **Voice Agents** (Samvaad) | Not integrated | — | Requires separate `apps.sarvam.ai` deployment/calling setup outside hackathon scope |
| 9 | **Token Factory** | Not integrated | — | OpenAI-compatible multi-model hosting; `sarvam-105b` already covers structured intent |
| 10 | **Content Studio** | Not integrated | — | Video/audio dubbing & voice cloning (`dubbing`, `voice_cloning` in SDK); not required for text/receipt desk |
| 11 | **Cowork** | Not integrated | — | Enterprise agent workspace outside API verification desk scope |

---

## Research Findings & Methodology

### 1. Natural Tamil Speech Baseline — `ai4bharat/IndicVoices` (`saaras:v4`)
- **Dataset & License:** `ai4bharat/IndicVoices`, config `tamil`, split `valid`, rows `0..9` (fixed order, no cherry-picking), **CC-BY-4.0 (AI4Bharat)**. Stored in [reports/indicvoices_ta_10.json](reports/indicvoices_ta_10.json).
- **Separated strictly from business-command evaluation.**

| Metric | Value |
| --- | ---: |
| Success / Failed | `10/10` · `0` |
| Macro-average WER / CER (`n=10`) | `0.371` / `0.0911` |
| Corpus-level WER / CER (`n=10`) | `0.4081` / `0.1057` |
| Macro WER / CER excl. `<unintelligible>` (`n=8`) | `0.3391` / `0.0745` |
| Latency (mean / median / range) | `3495.0 ms` / `2485.1 ms` / `1046.8–11134.4 ms` |
| Exact match | Row 5 (bank balance query): WER `0.0`, CER `0.0`, `1046.78 ms` |

*Limitation: 10 streamed samples are illustrative only and must not be generalized to population-level ASR performance.*

### 2. Experiment A — Public vs. Preview TTS Paired Study (10 pairs, sanitized)
Identical text across `en-IN`, `ta-IN`, `hi-IN`, `te-IN`, and `kn-IN` (ID `B17`, quantities `15` vs `50`, negation). Private model identifiers, endpoints, speaker IDs, and audio are excluded.

| Metric | `bulbul:v3` | Sarvam's latest TTS model |
| --- | ---: | ---: |
| Success / Valid WAV / Warnings | `10/10` · `10/10` · `0` | `10/10` · `10/10` · `0` |
| Mean / Median latency | `1833.1 ms` / `1389.3 ms` | **`1169.5 ms` / `881.0 ms`** |
| Saaras round-trip digit fidelity | `9/10` | **`10/10`** |

*Caveat: Automated Saaras digit fidelity measures number transcription only, not human comprehension. Experiment B (16 controlled Tamil/Tanglish clips, `pace=1.0`, `temperature` `0.3` vs `0.85`, two counterbalanced blinded arms) is prepared privately; **zero participant responses have been collected yet**.*

### 3. Controlled Policy Benchmark (`reports/benchmark.json`, oracle simulation)
Evaluated across `40` supported synthetic/injected cases (`6` unsupported excluded from common subset):

| Condition | Unsafe Simulated Executions | Correct Completions | Prompts |
| --- | ---: | ---: | ---: |
| Unprotected baseline | `21` | `9` | `0` |
| Conventional confirm-all | `0` | `9` | `40` |
| **MeiSol contracts + risk confirm** | **`0`** | **`8`** | **`14`** |

*Note: Uses idealized oracle confirmation on synthetic/injected faults; does not establish real-world human error rates.*

### 4. Reproducible Natural Provider Finding
In a controlled **2/2-trial ablation** on Odia (`od-IN`), `sarvam-105b` extracted `negated` / `B17` from Mayura's mixed-script text, but flipped to `affirmative` / `17` on Saaras's pure-Odia transcript. MeiSol blocked both unsafe proposals. See [SARVAM_FEEDBACK.md](SARVAM_FEEDBACK.md).

---

## Testing, CI & Security Guarantees

- **Automated tests:** `python -m pytest -q` → **`135 passed, 0 failed`** (`6.29s`).
- **Browser acceptance:** `python scripts/browser_acceptance.py` (headless Edge, desktop `1440×1000` & mobile `390×844`, zero horizontal overflow).
- **CI:** GitHub Actions `MeiSol CI` passing on `4ebe17c` (`18s`, run [52116557776](https://github.com/Prithic/MeiSol/actions/runs/52116557776/job/161151397453)).
- **Security & Approval Guarantees:**
  - Server-side API keys only (`local.env` / `.env` git-ignored); secret scan on changed files returned zero hits.
  - Expiring, one-use, session-bound confirmation tokens; blocked/negated/stale/duplicate/cross-session requests never mutate state.
  - Client & server `< 256`-byte empty-audio guards return HTTP `400` before calling upstream Saaras.
  - Verified negated intents return `NO_ACTION` and never authorize the prohibited action.
  - No confidential preview identifiers, URLs, endpoints, speaker IDs, or restricted audio are committed.

---

## Run Locally

```bash
python -m pip install -e ".[dev]"
python -m pytest -q                # 135 passing tests
python scripts/serve_inspector.py  # http://127.0.0.1:8765 (offline safe mode)
```

For live local validation, set `DEMO_MODE=false` and configure `SARVAM_API_KEY` inside git-ignored `local.env` or `.env`.

---

## Known Limitations & Roadmap

- Human-recorded 18-utterance business benchmark (`data/business_bench_18.json`) and Experiment B blinded listening responses are pending real participant collection.
- Public Render instance intentionally stays in `DEMO_MODE=true` to prevent unapproved metered API exposure.
- **Next steps:** Complete human listening study, expand native-script dispatch commands beyond English/Tamil/Tanglish/Hindi/Hinglish, and evaluate authenticated Voice Agents webhook integration.

## Supporting Documents
- [AUDIT.md](AUDIT.md) — Independent engineering & security audit
- [STRATEGY.md](STRATEGY.md) — Product positioning & competitive analysis
- [DEMO.md](DEMO.md) — 15s and 80s judge walkthrough scripts
- [SARVAM_FEEDBACK.md](SARVAM_FEEDBACK.md) — Sanitized reproducible API feedback
- [docs/DATASET_AUDIT.md](docs/DATASET_AUDIT.md) — Public Tamil speech dataset audit
- [docs/HUMAN_SPEECH_PROTOCOL.md](docs/HUMAN_SPEECH_PROTOCOL.md) — Consented recording & blinded listening protocol
- [docs/SPRINT8_RESEARCH_REPORT.md](docs/SPRINT8_RESEARCH_REPORT.md) — Sprint 8 dataset & research report
- [docs/HISTORY.md](docs/HISTORY.md) — 10-language matrix & milestone commit archive

*Created by [Prithic](https://github.com/Prithic) (**Team CODEVERSE**). **MeiSol** combines the Tamil roots **மெய்** (truth) and **சொல்** (word/speech).*

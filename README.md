# MeiSol Business (மெய்ச்சொல்)

**Your business, in your language.**

Built by **Team CODEVERSE** for the **Sarvam AI Year-End Hackathon 2026** (**Beta Testers** track).

- **Live Demo (offline safe mode):** [https://meisol-inspector.onrender.com/](https://meisol-inspector.onrender.com/)
- **Repository:** [https://github.com/Prithic/MeiSol](https://github.com/Prithic/MeiSol)
- [Review PR #1 and CI](https://github.com/Prithic/MeiSol/pull/1/checks) · [Review evidence](docs/FINAL_ADVERSARIAL_REVIEW.md)
- Render is a separate offline deployment. Run this branch locally for the reviewed behavior. The private video draft is on hold.

**Can Indian-language AI reliably communicate safety-critical business instructions and spoken confirmations?** The desk shows what a changed order ID or quantity costs. The lab tests interpretation and authorization. Listening research asks what people actually hear. Human results are pending.

---

## The Problem

Indian small-business dispatch desks (such as Tiruppur textile units) handle fast voice instructions across Tamil, Tanglish, Hindi, and English. Speech recognition and language models can preserve the gist of an instruction while silently altering a **critical field**:

- **Negation:** *"B17 order cancel pannadheenga"* (do not cancel B17) → dropped negative cancels the order.
- **Order ID:** `B17` → `PO_17`, `order 17`, `B_17`, or `17`.
- **Quantity / Amount:** `15` vs `50`, or `161` against `160` remaining on a `200`-piece purchase order.

**MeiSol Business** puts **supported command patterns, order limits and explicit session-bound approval** between a transcript and a simulated ledger change.

| Earlier desk capture (desktop) | Mobile View (390×844) |
| :---: | :---: |
| ![MeiSol Business Desktop](reports/screenshots/business.png) | ![MeiSol Business Mobile](reports/screenshots/business-mobile.png) |

---

## Product Capabilities & 60-Second Judge Walkthrough

Open the local desk below (all orders are fictional and isolated per browser session):

1. **B17 remaining?** → returns `"Order B17 (MeiSol Demo Retail): 40 of 200 dispatched, 160 pieces remaining."` and sets active context `B17`.
2. **Dispatch 15 from selected order** (`"Athula 15 pieces dispatch pannunga"`) → produces a **Verified Voice Receipt** (`40 → 55`, `145` remaining) awaiting explicit approval. Ledger stays at `40/200`.
3. **Approve dispatch** → updates the ledger atomically to `55/200` (`Receipt #1`), updates the real-session KPI strip, and enables a preview-only **Buyer voice note** (never sent externally).
4. **Block negation (Tamil)** (`"B17 ஆர்டர் அனுப்பாதீங்க"`) → blocked immediately (`No dispatch. A negative instruction was detected.`).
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
    D --> R["PO review"]
    R --> E
    P --> C["Supported grammar, active order and remaining quantity"]
    L --> V["Separate semantic contracts and authorization lab"]
    C --> H["Review original transcript and proposed change"]
    H --> E{"Explicit one-use approval"}
    E -- Approved and current --> S["Simulated ledger"]
    E -- Rejected or expired --> N["No ledger change"]
```

The desk label “Verified Voice Receipt” covers supported syntax and order checks only. A plausible wrong transcript can pass. Confirm the ID, quantity and intended action yourself.

- **Public Demo Mode (`DEMO_MODE=true`):** Runs entirely offline on Render with zero live API credentials, bounded sample fixtures, and browser speech synthesis fallback.
- **Local Live Mode (`DEMO_MODE=false`):** Routes real microphone audio to **Saaras (`saaras:v4`)**, PDFs to **Document AI**, translations to **Mayura (`mayura:v1`)**, and spoken receipts to **Bulbul (`bulbul:v3`)**. Global call budgets, `< 256`-byte empty-audio guards, and server-side keys remain enforced.

---

## Sarvam Integration Matrix (`sarvamai 0.1.54a1`)

The integration inventory describes earlier local runs. This review used offline tests. The revised PO extraction schema still needs a live retest.

| # | Official Product | Status | Implementation Location | Evidence / Value |
| --- | --- | --- | --- | --- |
| 1 | **Saaras** (`saaras:v4`) | **Live verified** | `src/meisol/saaras.py`, `src/meisol/config.py`, `scripts/eval_indicvoices_ta.py` | English human sample, 10-language round-trips, and 10-clip IndicVoices Tamil benchmark |
| 2 | **Bulbul** (`bulbul:v3`) | **Live verified** | `src/meisol/tts.py` | Magic-byte verified WAV spoken confirmation receipts & Experiment A baseline |
| 3 | **Mayura** (`mayura:v1`) | **Live verified** | `src/meisol/translate.py` | Cross-language confirmation read-back across 10 Indian languages with token checks |
| 4 | **Sarvam 105B** (`sarvam-105b`) | **Live verified** | `src/meisol/intent.py`, `src/meisol/config.py` | Structured intent proposal (`/lab` & pipeline); reproduced Odia negation flip |
| 5 | **Document AI** (`doc_ai`) | **Live verified** | `src/meisol/business.py`, `scripts/run_doc_ai_po.py` | Extracted two fictional PO PDFs: `tiruppur_po_B17.pdf` (`200`) & `madurai_po_B88.pdf` (`350`) |
| 6 | **Dictate** (`dictate`) | **Live verified** | `src/meisol/doc_dictate.py`, `scripts/probe_ecosystem.py` | Advisory independent STT cross-check (agreement never authorizes execution) |
| 7 | **Sarvam Prism** (`sarvam-prism`) | **Live verified** | `src/meisol/prism.py` | Advisory ambiguity scoring (`client.decisions.create`, e.g., `is_ambiguous: 0.9711`) |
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

### 2. Spoken receipt comprehension

Experiment A used ten fixed-order pairs. A speech recognizer transcribed the generated audio. A changed digit could originate in synthesis or recognition. Call order and sample size confound timing comparisons. Comparative results and playback are withheld pending permission.

Experiment B asks listeners to identify the order, quantity, warning and decision across two counterbalanced arms. No confirmed responses yet. [Engineering feedback](SARVAM_FEEDBACK.md) describes the reproduction task.

### 3. Controlled Policy Benchmark (`reports/benchmark.json`, oracle simulation)
Evaluated across `40` supported synthetic/injected cases (`6` unsupported excluded from common subset):

| Condition | Unsafe Simulated Executions | Correct Completions | Prompts |
| --- | ---: | ---: | ---: |
| Unprotected baseline | `21` | `9` | `0` |
| Conventional confirm-all | `0` | `9` | `40` |
| **MeiSol contracts + risk confirm** | **`0`** | **`8`** | **`14`** |

*Note: Uses idealized oracle confirmation on synthetic/injected faults; does not establish real-world human error rates.*

The missed completion was Tamil cancellation case `ta-03`. The contract checker missed action and ID evidence. This is a false block in the lab. The dispatch desk requires approval on every staged change.

### 4. Reproducible Natural Provider Finding
In a controlled **2/2-trial ablation** on Odia (`od-IN`), `sarvam-105b` extracted `negated` / `B17` from Mayura's mixed-script text, but flipped to `affirmative` / `17` on Saaras's pure-Odia transcript. MeiSol blocked both unsafe proposals. See [SARVAM_FEEDBACK.md](SARVAM_FEEDBACK.md).

---

## Run locally

```bash
python -m pip install -e ".[dev,browser]"
python -m pytest -q
python scripts/eval_business_18.py
python scripts/browser_acceptance.py
python scripts/serve_inspector.py
```

Open http://127.0.0.1:8765 with `DEMO_MODE=true`. Set `CHROME_PATH` to an installed Chromium browser for QA. CI runs pytest on Linux with Python 3.11. Browser acceptance and provider validation are separate. The default business evaluation runs six reference texts and counts missing recordings. Speech evaluation requires consent, explicit `--live`, credentials and approved spend. Install `.[dataset]` for optional dataset access. Recomputing stored Tamil metrics needs only the tests.

Keep keys in ignored local configuration. Live mode is intended for supervised local use. Budgets reset on restart. See the [review](docs/FINAL_ADVERSARIAL_REVIEW.md) for session limits, file checks and residual risks.

## Known Limitations & Roadmap

- Human-recorded 18-utterance business benchmark (`data/business_bench_18.json`) and Experiment B blinded listening responses are pending real participant collection.
- Public Render instance intentionally stays in `DEMO_MODE=true` to prevent unapproved metered API exposure.

## Supporting Documents
- [AUDIT.md](AUDIT.md) — Independent engineering & security audit
- [STRATEGY.md](STRATEGY.md) — Product positioning & competitive analysis
- [DEMO.md](DEMO.md) — offline judge walkthrough
- [SARVAM_FEEDBACK.md](SARVAM_FEEDBACK.md) — Sanitized reproducible API feedback
- [docs/DATASET_AUDIT.md](docs/DATASET_AUDIT.md) — Public Tamil speech dataset audit
- [docs/HUMAN_SPEECH_PROTOCOL.md](docs/HUMAN_SPEECH_PROTOCOL.md) — Consented recording & blinded listening protocol
- [docs/SPRINT8_RESEARCH_REPORT.md](docs/SPRINT8_RESEARCH_REPORT.md) — Sprint 8 dataset & research report
- [docs/HISTORY.md](docs/HISTORY.md) — 10-language matrix & milestone commit archive

*Created by [Prithic](https://github.com/Prithic) (**Team CODEVERSE**). **MeiSol** combines the Tamil roots **மெய்** (truth) and **சொல்** (word/speech).*

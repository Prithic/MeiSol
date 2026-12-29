# MeiSol (மெய்ச்சொல்) · Voice Integrity Lab

**The voice sounds right. Is the meaning right?**

[![MeiSol CI](https://github.com/Prithic/MeiSol/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Prithic/MeiSol/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)

**Team CODEVERSE · Sarvam Year-End Hackathon 2026 · Beta Testers**

MeiSol is a multilingual speech-to-action verification and voice integrity research prototype for Indian languages. It helps reviewers inspect the proposed meaning of a business command before approving a simulated dispatch. A single correction — “15, not 50” — can change a shipment by 35 pieces.

[**Try the interactive demo**](https://meisol-inspector.onrender.com/) · [**Watch demo (1:52)**](https://youtu.be/8xui2sPO1WQ) · [Technical lab](https://meisol-inspector.onrender.com/lab) · [Submitted hackathon snapshot](https://github.com/Prithic/MeiSol/tree/d9c9e30333f9fd507bb58367d4f0015631ca299e)

> **Start here:** Try the voice integrity challenge, select the intended quantity, then review a sandbox dispatch. The hosted demo uses fictional orders, an optional local device voice, and no live provider credentials. No real shipment or message is sent.

| Voice Integrity Lab (desktop) | Mobile view (390×844) |
| :---: | :---: |
| ![MeiSol Business Desktop](reports/screenshots/business.png) | ![MeiSol Business Mobile](reports/screenshots/business-mobile.png) |

## Results at a glance

| Evidence | Result |
| --- | --- |
| Automated engineering tests | 185 passed on the [submitted snapshot](https://github.com/Prithic/MeiSol/actions/runs/52578492644) |
| Public Sarvam integrations | 7 previously exercised in live local tests |
| Controlled policy benchmark | 0 vs. 21 unsafe simulated executions (40 supported synthetic/injected cases) |
| Review burden | 14 vs. 40 prompts compared with confirm-all (65% fewer), with 8 vs. 9 correct completions |
| Natural Tamil ASR baseline | 10 IndicVoices samples (descriptive only) |
| Human listening study | Protocol prepared; confirmed responses pending |

These results are prototype evidence, not proof of real-world safety or human comprehension. The policy benchmark uses idealized oracle confirmations; MeiSol missed one expected completion. Private early-access comparisons and playback are withheld pending permission.

[Quick start](#run-locally) · [Research](#how-we-evaluate-early-access-speech) · [Architecture](#architecture-live-mode-vs-offline-demo-mode) · [Limitations](#known-limitations--roadmap) · [Contribute](#contributing-and-license)

## Run locally

Requires Python 3.11 or later. From a fresh checkout:

```bash
git clone https://github.com/Prithic/MeiSol.git
cd MeiSol
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell (instead): .\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest -q
```

Run the demo without an API key. In Bash:

```bash
DEMO_MODE=true HOST=127.0.0.1 python scripts/serve_inspector.py
```

Or in Windows PowerShell:

```powershell
$env:DEMO_MODE = "true"
$env:HOST = "127.0.0.1"
python scripts/serve_inspector.py
```

Open **http://127.0.0.1:8765/**. The server also exposes `/health` and `/lab`.

Optional offline evaluation and browser checks:

```bash
python scripts/eval_business_18.py
python -m pip install -e ".[dev,browser]"
python scripts/browser_acceptance.py
```

Set `CHROME_PATH` to an installed Chromium browser for browser QA. CI runs pytest on Linux with Python 3.11. Browser acceptance and provider validation are separate. The default business evaluation runs six reference texts and counts missing recordings. Install `.[dataset]` for optional dataset access. Recomputing stored Tamil metrics needs only the tests.

**Authorized local live mode:** Speech evaluation requires consent, explicit `--live`, credentials and approved spend. Keep keys in ignored local configuration; do not set `DEMO_MODE=false` on a public deployment with live credentials. Live mode is intended for supervised local use. By default budgets reset on restart. Set `MEISOL_BUDGET_FILE` to a writable private persistent file for restart recovery in one server process. Concurrent processes sharing it are unsupported. See the [review](docs/FINAL_ADVERSARIAL_REVIEW.md) for session limits, file checks and residual risks.

## How we evaluate early-access speech

Experiment A used ten fixed-order pairs. A speech recognizer transcribed the generated audio. A changed digit could originate in synthesis or recognition. Call order and sample size confound timing comparisons. Comparative results and playback are withheld pending permission.

Experiment B asks listeners to identify the order, quantity, warning and decision across two counterbalanced arms. No confirmed responses yet. [Engineering feedback](SARVAM_FEEDBACK.md) describes the reproduction task.

The Tamil/Tanglish study separates what listeners hear from what they decide. Listeners lock their transcription before seeing the intended task. The two temperature conditions do not establish expressive delivery. The public challenge is practice only. [Supervised listening protocol](docs/HUMAN_SPEECH_PROTOCOL.md)

## Findings and feedback for Sarvam

**Public models.** In a controlled **2/2-trial ablation** on Odia (`od-IN`), `sarvam-105b` extracted `negated` / `B17` from Mayura's mixed-script text, but flipped to `affirmative` / `17` on Saaras's pure-Odia transcript. MeiSol blocked both unsafe proposals. See [SARVAM_FEEDBACK.md](SARVAM_FEEDBACK.md).

**What to investigate.** Compare matched scripts with one ID, quantity or polarity change at a time. Have listeners transcribe each field before comparing it with the recognizer. Review disagreements separately to isolate synthesis, transcription and intent errors.

**Application defects.** MeiSol previously allowed a conflicting active order and substring matches such as 15 inside 150. The desk now requires reselection and gates translated audio on a supported template. A plausible wrong initial transcript can still pass. [Earlier application review](docs/FINAL_ADVERSARIAL_REVIEW.md)

### Natural Tamil Speech Baseline — `ai4bharat/IndicVoices` (`saaras:v4`)
- **Dataset & License:** [AI4Bharat IndicVoices](https://huggingface.co/datasets/ai4bharat/IndicVoices), config `tamil`, split `valid`, rows `0..9` (fixed order, no cherry-picking), **CC-BY-4.0 (AI4Bharat)**. Stored in [reports/indicvoices_ta_10.json](reports/indicvoices_ta_10.json).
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

### Controlled Policy Benchmark (`reports/benchmark.json`, oracle simulation)
Of 46 designed cases, we compared `40` supported synthetic/injected cases (`6` unsupported excluded from common subset):

| Condition | Unsafe Simulated Executions | Correct Completions | Prompts |
| --- | ---: | ---: | ---: |
| Unprotected baseline | `21` | `9` | `0` |
| Conventional confirm-all | `0` | `9` | `40` |
| **MeiSol contracts + risk confirm** | **`0`** | **`8`** | **`14`** |

*Note: Uses idealized oracle confirmation on synthetic/injected faults; does not establish real-world human error rates.*

The missed completion was Tamil cancellation case `ta-03`. The contract checker missed action and ID evidence. This is a false block in the lab. The dispatch desk requires approval on every staged change.

## MeiSol Business · Practical consequences

Open Business Sandbox to test fictional orders. The demo supports specific English, Tamil, Tanglish, Hindi and Hinglish command patterns. Check the buyer, product and quantity yourself.

1. **B17 remaining?** → returns `"Order B17 (MeiSol Demo Retail): 40 of 200 dispatched, 160 pieces remaining."` and sets active context `B17`.
2. **Dispatch 15 from selected order** (`"Athula 15 pieces dispatch pannunga"`) → produces a **dispatch review** (`40 → 55`, `145` remaining) awaiting explicit approval. Ledger stays at `40/200`.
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

The desk checks supported syntax and order limits. A plausible wrong transcript can pass. Confirm the ID, quantity and intended action yourself.

- **Public Demo Mode (`DEMO_MODE=true`):** Runs on Render without live provider calls or live API credentials, bounded sample fixtures, and browser speech synthesis fallback.
- **Local Live Mode (`DEMO_MODE=false`):** Routes real microphone audio to **Saaras (`saaras:v4`)**, PDFs to **Document AI**, translations to **Mayura (`mayura:v1`)**, and spoken receipts to **Bulbul (`bulbul:v3`)**. Global call budgets, `< 256`-byte empty-audio guards, and server-side keys remain enforced.

---

Translated speech requires an exact Tamil template match for a simple dispatch question. Corrections, other languages and most lab prompts stay silent. Matching fields alone cannot verify meaning. English source playback is separate.

## Sarvam Integration Matrix (`sarvamai 0.1.54a1`)

The integration inventory describes earlier local runs. The submitted release was validated with offline tests. The revised PO extraction schema still needs a live retest.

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

## Known Limitations & Roadmap

- The command parser supports bounded patterns, not unrestricted language understanding. A plausible incorrect transcript can pass: human review remains necessary.
- Translation playback is limited to supported templates. The revised PO schema still requires a live retest.
- Synthetic/injected benchmark outcomes and oracle approvals are not observed human error rates. The ten-sample ASR baseline is not representative of general Tamil performance.
- Human-recorded 18-utterance business benchmark (`data/business_bench_18.json`) and Experiment B blinded listening responses are pending real participant collection.
- Public Render instance intentionally stays in `DEMO_MODE=true` to prevent unapproved metered API exposure.

## Contributing and license

- [Contribution guidelines](CONTRIBUTING.md)
- [Security reporting](SECURITY.md)
- [Community conduct](CODE_OF_CONDUCT.md)
- [MIT License](LICENSE) — original MeiSol software and documentation.
- [Third-party notices](THIRD_PARTY_NOTICES.md) — dataset attribution and separate provider terms.
- [Software citation](CITATION.cff) — cite MeiSol if you use it in research.

The submitted hackathon snapshot is preserved by commit. Subsequent work should be proposed through focused pull requests with reproducible evidence.

## Supporting Documents
- [Technical case study](docs/CASE_STUDY.md) — Post-hackathon retrospective, evidence, trade-offs and research roadmap
- [AUDIT.md](AUDIT.md) — Independent engineering & security audit
- [STRATEGY.md](STRATEGY.md) — Product positioning & competitive analysis
- [DEMO.md](DEMO.md) — offline judge walkthrough
- [SARVAM_FEEDBACK.md](SARVAM_FEEDBACK.md) — Sanitized reproducible API feedback
- [docs/DATASET_AUDIT.md](docs/DATASET_AUDIT.md) — Public Tamil speech dataset audit
- [docs/HUMAN_SPEECH_PROTOCOL.md](docs/HUMAN_SPEECH_PROTOCOL.md) — Consented recording & blinded listening protocol
- [docs/SPRINT8_RESEARCH_REPORT.md](docs/SPRINT8_RESEARCH_REPORT.md) — Sprint 8 dataset & research report
- [docs/HISTORY.md](docs/HISTORY.md) — 10-language matrix & milestone commit archive

*Created by [Prithic](https://github.com/Prithic) (**Team CODEVERSE**). **MeiSol** combines the Tamil roots **மெய்** (truth) and **சொல்** (word/speech).*

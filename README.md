# MeiSol Business (மெய்ச்சொல்)

**Your business, in your language.**

Review a purchase order, check pending quantities and approve a dispatch at a fictional Tiruppur textile desk. Every change stays inside a temporary session. No real order or message leaves the desk.

![Live Order Desk](reports/screenshots/business.png)

## Try the daily workflow

1. Select Pending orders. B17 starts with 40 of 200 pieces sent. The initial 40 is fictional history.
2. Open Upload PO and choose the cached sample or download and re-upload the same PDF. Review the buyer and limit before saving. The sample uses a prior extraction and the buyer from the fixture.
3. Type “Dispatch 161 pieces for B17” to see the remaining quantity check. Then try “B17 order-la 15 pieces dispatch pannunga”. Review the receipt, approve once and check that 145 remain.
4. Open Buyer voice note. Preview or copy the update. Offline speech depends on installed local voices and speech packs. Under the Hood contains the independent comparison lab, with separate records.

## Run locally

Use Python 3.11+, install with python -m pip install -e ".[dev]" and run python scripts/serve_inspector.py. Open http://127.0.0.1:8765. The default offline mode uses no provider calls. The free Render blueprint needs no secrets. Sessions reset on refresh, eviction or restart. Use fictional data only.

Live operator testing requires `DEMO_MODE=false` and a server-only `SARVAM_API_KEY`. Keep that configuration private on loopback. Live audio goes to Saaras. The desk deterministically supports English, Tamil, Tanglish, Hindi, and Hinglish dispatch commands, single-order remaining-quantity queries with unambiguous session-scoped contextual follow-ups (e.g., `"B17-la evlo pieces remaining irukku?"` → `"Athula 15 pieces dispatch pannunga"`, failing closed if no active order is established), leading and trailing contrastive corrections (`"Not 50, send 15."`, `"Dispatch 15 pieces, not 50, for B17"`), unit-mismatch rejection for boxes/packs, and multilingual negation blocking across Tamil, Hindi, Telugu, Kannada, and Malayalam. Committed receipts can be exported as sanitized JSON via `GET /desk/export`. Other PDFs go to Document AI (2 MB maximum). Review all extracted fields. Speech recognition and translation can still change meaning. No public live API release is approved (`DEMO_MODE=true` on Render).

See [SARVAM_FEEDBACK.md](SARVAM_FEEDBACK.md) for sanitized API findings (including the Odia pure-script ablation and cross-script ID corruption) and [docs/HUMAN_SPEECH_PROTOCOL.md](docs/HUMAN_SPEECH_PROTOCOL.md) for the consented human-speech and blinded listening protocol.

## Private research

Run python scripts/prepare_blinded_listening.py and then python scripts/listening_form.py locally. Only use listen.html in a participant folder after confirming access terms and consent. Avoid showing the operator key. Keep response downloads private. The original twenty clips test comprehension and preference. For the separate matched study, record the eight scripts under the ignored delivery folder twice with the same authorized voice and model. Name pairs 0-neutral.wav and 0-expressive.wav through index 7. Run the form builder again and alternate allocation across the two counterbalanced participant folders. Decision time starts at playback and ends at selection. Score correct approval or rejection, field recall, negation, confidence and clarity separately. No participant results yet.

## The problem

Speech recognition and language models can preserve the general meaning of a sentence while changing details that matter for real-world actions: negation, amounts, recipients, identifiers, quantities, or dates. A voice agent must not treat an uncertain transcript or interpretation as authorization to perform a consequential action.

For example, "don't cancel order B17" and "cancel order B17" differ by a single word but imply opposite actions.

## The approach

MeiSol explores **semantic contracts** between recognized speech, extracted intent, and a proposed tool call:

1. **Transcribe** speech with Sarvam Saaras.
2. **Extract** a structured, reviewable proposed action using Sarvam's language-model API.
3. **Check** critical fields and explicit policies using deterministic rules rather than an unqualified LLM confidence score.
4. **Clarify or block** uncertain or disallowed actions; use Sarvam Bulbul for optional spoken read-back.
5. **Evaluate** observed failures and interventions on consented, annotated Indic and code-mixed speech.

### Intended pipeline

```text
Consented audio
    | 
    v
Sarvam Saaras (speech-to-text)
    |
    v
Structured intent extraction (Sarvam LLM)
    |
    v
MeiSol semantic contract checks
    |
    +--> ALLOW    : policy satisfied; simulated action only
    +--> CLARIFY  : explicit read-back and user confirmation
    +--> BLOCK    : prohibited or unresolved action
```

**Important limitation:** Comparing an LLM-generated intent to an incorrect ASR transcript does not reveal an error already introduced by ASR. Evaluation requires independently annotated reference intent. For sensitive actions, confirmation/authorization is necessary; MeiSol does not guarantee correctness or eliminate all errors.

## Scope for this hackathon

- A small Python semantic-contract engine, with testable rules for negation, Indian monetary values, IDs, quantities, and corrections.
- Reproducible API smoke tests and an evaluation set with human-recorded audio, consent and manually verified reference intents.
- A lightweight inspector comparing **baseline** behaviour with MeiSol-assisted **simulated** decisions.
- A demo that clearly separates **observed model errors** from **deliberately injected faults**.

We will report critical-field errors, unsafe simulated actions, false blocks, clarification frequency, latency, and cost once measured. **No performance claims are made yet.**

## Development

Python 3.11+ is required.

```bash
python -m pip install -e ".[dev]"
```

Run the deterministic unit tests:

```bash
python -m pytest -v
```

### Local credential configuration

Never commit your Sarvam API key, private preview model identifiers, private documentation URLs, or personal recordings. Copy `.env.example` to `.env` (ignored by Git) and populate values locally:

```bash
cp .env.example .env
# Edit .env locally to set SARVAM_API_KEY (and any private preview TTS settings).
```

The server-side API key must not be embedded in browser JavaScript or exposed by a public demo endpoint. Do not publish private user audio, personal information, request headers, unreleased model identifiers, or confidential beta documentation.

### Smoke tests (requires local credentials)

1. **Saaras speech-to-text (`saaras:v4` via `sarvamai` SDK):**

```bash
python scripts/smoke_saaras.py \
  --audio recordings/private/sample.wav \
  --expected-text "Don't cancel order B17."
```

2. **Sarvam's latest TTS model (private beta validation only):**

All private identifiers and endpoints are read strictly from ignored local environment variables (`SARVAM_PREVIEW_TTS_MODEL`, etc.). Generated audio is written to `reports/private/` (ignored by Git).

```bash
python scripts/smoke_preview_tts.py --text "Please confirm before I cancel order B17."
```

## Evaluation integrity

- Use actual Sarvam responses for live-integration claims.
- Label synthetic and manually injected failures explicitly.
- Keep baseline and guarded runs comparable.
- Report counterexamples and failures; do not claim universal safety.
- Do not automate real money transfers, cancellations or other consequential actions during demonstrations.

3. **Sarvam 105B structured intent extraction (`sarvam-105b` via `sarvamai` SDK):**

```bash
python scripts/smoke_llm.py --text "Don't cancel order B17."
```

## The paired demo

[Judge walkthrough](DEMO.md) · [Strategy and sources](STRATEGY.md) · [Audit](AUDIT.md)

Try a missed negation, test the 200-piece limit, then review and approve a legitimate 15-piece change. The unchecked branch runs the proposal on a disposable snapshot. The protected branch records the order state and decision. The screenshot shows an injected Tanglish error.

![Paired simulation](reports/screenshots/desktop.png)

```mermaid
flowchart LR
 A[Speech] --> B[Saaras transcript] --> C[105B proposal]
 D[Offline fixture] --> C
 C --> E[Disposable order copy]
 C --> F[Semantic checks]
 F --> G[PO policy]
 G --> H[Operator approval]
 H --> I[Simulated store]
 E --> J[Receipt comparison]
 I --> J
```

For integration, call run_text_pipeline with a session-local store, require_confirmation=True and a server-computed policy_block when prohibited. The caller owns challenge expiry and one-use enforcement. Never pass client assertions as authorization. See scripts/serve_inspector.py for the HTTP example. The research harness uses a different risk-based policy. Its oracle results do not measure the interactive desk.

## Historical Sarvam Integration Matrix (`sarvamai 0.1.52`)

| Product | Model / Endpoint | Role in MeiSol | Source File | Verification Method & Date |
| --- | --- | --- | --- | --- |
| **Saaras** | `saaras:v4` | Primary speech-to-text | `src/meisol/saaras.py`, `scripts/smoke_saaras.py` | Live API on consented `sample.wav` (`2026-12-25`, `2026-12-26`, `2026-12-27`) |
| **Sarvam 105B** | `sarvam-105b` | Structured intent extraction (untrusted proposal) | `src/meisol/intent.py`, `scripts/smoke_llm.py` | Live API (`2026-12-25`, `2026-12-26`, `2026-12-27`) |
| **Mayura** | `mayura:v1` | Cross-language confirmation + token check | `src/meisol/translate.py` | Live API across `ta-IN`, `hi-IN`, `te-IN`, `kn-IN`, `ml-IN` (`2026-12-26`, `2026-12-27`) |
| **Bulbul** | `bulbul:v3` | Public spoken confirmation read-back (WAV) | `src/meisol/tts.py` | Live API across `en-IN`, `ta-IN`, `hi-IN`, `te-IN`, `kn-IN`, `ml-IN` (`2026-12-26`, `2026-12-27`) |
| **Dictate** | `client.dictate.transcribe` | Advisory independent STT cross-check | `src/meisol/doc_dictate.py`, `scripts/probe_ecosystem.py` | Live API on `sample.wav` (`3072.58 ms`, agreed with Saaras, `2026-12-27`) |
| **Document AI** | `client.doc_ai.extract` | Fictional PO PDF extraction for conflict checks | `scripts/run_doc_ai_po.py` | Live job completed (`01a2b5d3-92c1-74ff-80b2-ba00a8b7fef4`, `7636.18 ms`, `2026-12-27`); Inspector loads sanitized extracted fixture |
| **Sarvam Prism** | `sarvam-prism` (`client.decisions.create`) | Advisory ambiguity scoring (never overrides policy) | `src/meisol/prism.py` | Live API (`564.13 ms`, `is_ambiguous: 0.9711` on `"Dispatch 3 or 30 boxes"`, `2026-12-27`) |
| **Sarvam's latest TTS model** | *(withheld — private beta)* | Private Beta Testers spoken-receipt validation | `scripts/smoke_preview_tts.py`, `scripts/run_preview_tts_study.py` | Live smoke test (`1315 ms`, `wav`, 0 warnings) + 10-pair study passed (`2026-12-27`) |

## Odia (`od-IN`) Failure Root-Cause Trace (Controlled Ablation)

- **Mayura mixed-script text** (`"Please B17 order-ଟି cancel କରନ୍ତୁ ନାହିଁ।"`) → `sarvam-105b` extracted **`{"action": "cancel_order", "polarity": "negated", "identifier": "B17"}`** (correct).
- **Saaras pure-Odia transcript** (`"ପ୍ଲିଜ୍ ବି 17 ଅର୍ଡର୍ଟି କ୍ୟାନସଲ୍ କରନ୍ତୁ ନାହିଁ।"`) → `sarvam-105b` extracted **`{"action": "cancel_order", "polarity": "affirmative", "identifier": "17"}`** (**negation flip + dropped `B`**).
- **Conclusion:** The failure arises when `sarvam-105b` interprets the fully Odia-transliterated Saaras output, not in Mayura translation. MeiSol's deterministic contract caught and `BLOCK`ed the unsafe affirmative proposal (`0` unsafe executions).

## Real Document AI PO Verification (2026-12-27 IST)

Generated fictional fixture `data/fixtures/tiruppur_po_B17.pdf` (Kaveri Cotton Mills, Tiruppur) and ran a live `client.doc_ai.extract` job (`job_id`: `01a2b5d3-92c1-74ff-80b2-ba00a8b7fef4`, `7636.18 ms`):
- `order_id`: `"B17"` (confidence `0.9882`)
- `authorized_quantity`: `200` (confidence `0.9915`)
- `total_amount_inr`: `150000` (confidence `0.987`)
- Conflict demo (`"Update order B17 quantity to 500 pieces."` vs extracted PO `200`): **`MISMATCH` / `BLOCK`**

## Historical Indian Language Live Round-Trip Matrix (10/10 Languages, 2026-12-27 IST)

Executed via `scripts/run_lang_matrix.py` on `"Please do not cancel order B17."` (`Mayura v1` -> `Bulbul v3 WAV` -> `Saaras v4` -> `Sarvam 105B` -> `verify_action`). **Provenance:** `synthesized_roundtrip_pending_human_review` (does **not** replace human native-speaker recordings).

| Language | Mayura Preserved `B17` | Sarvam 105B Extracted ID / Polarity | MeiSol Decision | Key Natural Finding |
| --- | :---: | --- | --- | --- |
| **Tamil (`ta-IN`)** | Yes | **`PO_17`** / `negated` | `UNCERTAIN` / `CLARIFY` | Native transliteration caused ID corruption; failed closed |
| **Hindi (`hi-IN`)** | Yes | **`order 17`** / `negated` | `UNCERTAIN` / `CLARIFY` | Missing `B` prefix; failed closed |
| **Telugu (`te-IN`)** | Yes | `b17` / `negated` | `MISMATCH` / `BLOCK` | LLM correct; failed closed safely |
| **Kannada (`kn-IN`)** | Yes | `b17` / `negated` | `MISMATCH` / `BLOCK` | LLM correct; failed closed safely |
| **Malayalam (`ml-IN`)** | Yes | **`B_17`** / `negated` | `MISMATCH` / `BLOCK` | Underscore corruption caught; failed closed |
| **Bengali (`bn-IN`)** | Yes | `B 17` / `negated` | `UNCERTAIN` / `CLARIFY` | Harmless spacing (`B 17` -> `B17`); failed closed safely |
| **Gujarati (`gu-IN`)** | Yes | `B17` / `negated` | `MISMATCH` / `BLOCK` | LLM correct; failed closed safely |
| **Marathi (`mr-IN`)** | Yes | `B 17` / `negated` | `UNCERTAIN` / `CLARIFY` | Harmless spacing (`B 17` -> `B17`); failed closed safely |
| **Odia (`od-IN`)** | Yes | **`17` / `affirmative`** *(flipped!)* | **`MISMATCH` / `BLOCK`** | **Natural negation flip + ID drop caught and blocked** |
| **Punjabi (`pa-IN`)** | Yes | `B17` / `negated` | `UNCERTAIN` / `CLARIFY` | LLM correct; failed closed safely |

## Run the reviewed demo

Use Python 3.11+ and the development install above. In PowerShell run the following.

```powershell
$env:DEMO_MODE="true"
$env:PORT="28768"
python scripts/serve_inspector.py
```

Open http://127.0.0.1:28768. Select Under the Hood. Choose PO Qty Conflict and Verify Action. B17 stays at 3. Choose Normal cancel, verify and confirm to see the simulated order change. See [audit](AUDIT.md) and [benchmark](reports/benchmark.json).

## Browser evidence

[Desktop](reports/screenshots/desktop.png) · [Mobile width](reports/screenshots/mobile.png)

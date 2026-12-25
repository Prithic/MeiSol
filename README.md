# MeiSol (மெய்ச்சொல்)

**Preserve meaning before machines act.**

MeiSol is an experimental, open-source **Indic speech-to-action semantic verification** project built for the [Sarvam AI Year-End Hackathon 2026](https://www.sarvam.ai/year-end-hackathon).

> **Status: Day 1 live smoke tests verified (Saaras + Sarvam 105B).** Single authenticated smoke tests have succeeded for `saaras:v4` (speech-to-text) and `sarvam-105b` (structured intent extraction) alongside deterministic semantic-contract unit tests. No benchmark or safety improvement claims are made yet. Private validation for Sarvam's latest TTS model is pending local preview configuration.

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

## Day 1 live smoke-test log (2026-12-25 IST)

Single authenticated smoke tests executed on a local, consented, git-ignored recording (`recordings/private/sample.wav`, expected utterance `"Don't cancel order B17."`). These are connectivity/contract smoke tests only — **not** a benchmark.

| Integration | Public model | Status | Latency | Summary |
| --- | --- | --- | ---: | --- |
| Speech-to-text | `saaras:v4` | Passed (`request_id`: `20261225_cfb478d9-dd49-47c5-87ec-b62fb17ed48a`) | 2409.83 ms | Transcript `"Don't cancel order B17."`, detected `en-IN` (`1.0`), polarity `negated` (matches expected) |
| Intent extraction + verification | `sarvam-105b` | Passed | 971.27 ms | Extracted `cancel_order` (`polarity: negated`, `identifier: B17`); deterministic check returned `ALLOW` (`simulated_only: true`) |
| Latest TTS model (private beta) | *(withheld)* | Pending | — | Local preview model configuration not yet added to ignored `local.env` |

## Project status

- [x] Public repository and project scope
- [x] Minimal Python package (`src/meisol/`) and deterministic semantic-contract tests (42 passing)
- [x] Saaras (`saaras:v4`), Sarvam 105B (`sarvam-105b`), and private preview-TTS smoke-test scripts implemented
- [x] Verified live Saaras API call (`saaras:v4`)
- [x] Verified live structured intent extraction call (`sarvam-105b`)
- [ ] Verified private access to Sarvam's latest TTS model (pending local configuration)
- [ ] Spoken confirmation
- [ ] Human-recorded evaluation cases
- [ ] Inspector and deployed demonstration
- [ ] Reproducible benchmark report

## Links

- [Sarvam Year-End Hackathon](https://www.sarvam.ai/year-end-hackathon)
- [Sarvam API documentation](https://docs.sarvam.ai/)

---

Created by [Prithic](https://github.com/Prithic). *MeiSol* combines the Tamil roots **மெய்** (truth) and **சொல்** (word or speech).

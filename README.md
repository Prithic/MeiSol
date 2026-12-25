# MeiSol (மெய்ச்சொல்)

**Preserve meaning before machines act.**

MeiSol is an experimental, open-source **Indic speech-to-action semantic verification** project built for the [Sarvam AI Year-End Hackathon 2026](https://www.sarvam.ai/year-end-hackathon).

> **Status: Day 1 scaffold and deterministic tests implemented.** This repository includes the initial `src/meisol/` package, smoke-test scripts, and unit tests for deterministic semantic contracts. Live Sarvam API verification is **pending local API key configuration and a consented test recording**; no live API results or safety claims are reported yet.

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

## Project status

- [x] Public repository and project scope
- [x] Minimal Python package (`src/meisol/`) and deterministic semantic-contract tests
- [x] Saaras (`saaras:v4`) and private preview-TTS smoke-test scripts implemented
- [ ] Verified live Saaras API call (pending local `SARVAM_API_KEY` and consented audio)
- [ ] Verified private access to Sarvam's latest TTS model (pending local configuration)
- [ ] Structured intent integration (planned with `sarvam-105b`)
- [ ] Spoken confirmation
- [ ] Human-recorded evaluation cases
- [ ] Inspector and deployed demonstration
- [ ] Reproducible benchmark report

## Links

- [Sarvam Year-End Hackathon](https://www.sarvam.ai/year-end-hackathon)
- [Sarvam API documentation](https://docs.sarvam.ai/)

---

Created by [Prithic](https://github.com/Prithic). *MeiSol* combines the Tamil roots **மெய்** (truth) and **சொல்** (word or speech).

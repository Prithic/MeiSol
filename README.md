# MeiSol (மெய்ச்சொல்)

**Preserve meaning before machines act.**

MeiSol is an experimental, open-source **Indic speech-to-action semantic verification** project built for the [Sarvam AI Year-End Hackathon 2026](https://www.sarvam.ai/year-end-hackathon).

> **Status: early development.** This repository currently documents the design and intended experiments. It does **not** yet demonstrate a working Sarvam integration or validated improvements in safety.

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

Python 3.11+ is recommended. Integration dependencies and setup commands will be documented alongside the first implemented smoke test.

Never commit your Sarvam Indus API key. Configure it locally as an environment variable or in a local `.env` file (which is ignored by Git).

```bash
# Example of local environment configuration only.
# Replace the placeholder locally; do not paste a real key into issues, PRs or logs.
SARVAM_API_KEY=your_local_key_here
```

The server-side API key must not be embedded in browser JavaScript or exposed by a public demo endpoint. Do not publish private user audio, personal information, request headers, unreleased model identifiers, or confidential beta documentation.

## Evaluation integrity

- Use actual Sarvam responses for live-integration claims.
- Label synthetic and manually injected failures explicitly.
- Keep baseline and guarded runs comparable.
- Report counterexamples and failures; do not claim universal safety.
- Do not automate real money transfers, cancellations or other consequential actions during demonstrations.

## Project status

- [x] Public repository and project scope
- [ ] Verified live Saaras API call
- [ ] Initial semantic-contract tests
- [ ] Structured intent integration
- [ ] Spoken confirmation
- [ ] Human-recorded evaluation cases
- [ ] Inspector and deployed demonstration
- [ ] Reproducible benchmark report

## Links

- [Sarvam Year-End Hackathon](https://www.sarvam.ai/year-end-hackathon)
- [Sarvam API documentation](https://docs.sarvam.ai/)

---

Created by [Prithic](https://github.com/Prithic). *MeiSol* combines the Tamil roots **மெய்** (truth) and **சொல்** (word or speech).

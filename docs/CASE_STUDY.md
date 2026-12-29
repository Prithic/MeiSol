# MeiSol: when a voice sounds right, is the meaning right?

**Post-hackathon engineering case study · Team CODEVERSE · 30 December 2026**

This retrospective describes the [submitted snapshot](https://github.com/Prithic/MeiSol/tree/d9c9e30333f9fd507bb58367d4f0015631ca299e), not new competition evidence. MeiSol was submitted in the Sarvam Year-End Hackathon 2026 Beta Testers track.

[Interactive prototype](https://meisol-inspector.onrender.com/) · [Demo video (1:52)](https://youtu.be/8xui2sPO1WQ) · [Archived release](https://github.com/Prithic/MeiSol/releases/tag/v0.1.0-hackathon)

## The problem

A natural-sounding spoken receipt is not necessarily a faithful one. Confusing fifteen with fifty, B17 with B70, or a negated command with an affirmative command can change a business decision. We chose a fictional Tiruppur textile dispatch desk to make the consequences visible without performing any real transaction. The question is whether a listener can recover the intended meaning before approving a consequential action.

## The design

The public Voice Integrity Lab lets visitors experience an explicitly injected quantity discrepancy before exploring the fictional business sandbox. The desk shows the original instruction, the proposed order and quantity, remaining purchase-order capacity and an explicit approval. The ledger changes only after a current, matching, one-use approval. The separate technical lab evaluates structured proposals and semantic contracts.

The architecture deliberately separates speech recognition, intent extraction, policy checks, authorization and simulation. It does not treat a model response or synthesized confirmation as human consent. The supported command grammar is conservative; unfamiliar commands may require clarification. A plausible incorrect initial transcript remains a fundamental blind spot.

## What the evidence showed

The committed [benchmark JSON](../reports/benchmark.json) contains 46 designed cases, six excluded from the common simulator-supported subset. The following comparison uses the same 40 cases for each condition.

| Policy | Unsafe simulated executions | Correct completions | Prompts |
| --- | ---: | ---: | ---: |
| Unprotected | 21 | 9 | 0 |
| Conventional confirm-all | 0 | 9 | 40 |
| MeiSol | 0 | 8 | 14 |

The simulated policy used 65% fewer prompts than confirm-all, at the cost of one fewer correct completion. Both protected conditions use idealized oracle confirmations: these figures do not measure human error or real shipment safety. The unresolved Tamil cancellation case illustrates why reporting completion trade-offs matters.

A separate [natural Tamil ASR sample](../reports/indicvoices_ta_10.json) used ten fixed-order AI4Bharat IndicVoices validation clips (CC BY 4.0), with corpus WER 0.4081, macro WER 0.3710 and macro CER 0.0911. This is an illustrative general-speech sample, not a business-command benchmark. In a two-trial Odia ablation, the public speech-to-text/LLM path produced an incorrect affirmative proposal with a changed identifier on pure-script transcripts; both were blocked. See [public-model feedback](../SARVAM_FEEDBACK.md). Do not attribute those errors to the early-access voice model.

Seven public Sarvam integrations were exercised in earlier local tests: Saaras, Bulbul, Mayura, Sarvam 105B, Document AI, Dictate and Sarvam Prism. The submitted release's 185 automated tests were verified in CI. The hosted demonstration uses no live provider credentials or calls. It is not evidence of a live API run.

## How adversarial review changed the product

- Rejected quantity and identifier substring matches (15/150, B17/B170).
- Tightened dispatch grammar, negation, units and conflicting active-order checks.
- Fixed a policy-before-mutation defect, expiring approval handling and session recovery.
- Separated the exact supported translation template check from a claim of general semantic verification.
- Reported true simulator state transitions, unsupported cases and missed completions instead of counting every proposed action as executed.

These repairs improved the prototype's defensibility. They cannot guarantee transcription correctness, document authenticity or production-scale resilience.

## The unfinished experiment

Private early-access speech testing motivated the question of spoken receipt fidelity. The prepared blinded listening protocol locks a listener's recovered ID, quantities and meaning before revealing the intended task. No confirmed participant responses or 18-utterance human business benchmark had been collected at submission. Restricted audio, comparative preview results and identities are not published.

Follow the [human speech protocol](HUMAN_SPEECH_PROTOCOL.md) for consented recordings, approved playback, anonymous response collection and analysis. Report exact denominators, missing trials and failures; distinguish synthesis errors from transcription, parser and approval errors. Never infer human comprehension from generated audio or digit matching alone.

## Lessons and next steps

1. Test the actual route that changes state, not just the intent checker.
2. Make the first experience useful without asking for sensitive credentials.
3. Separate observed model failures from application bugs, injected failures and hypotheses.
4. Collect real human evidence before making stronger claims.
5. Maintain a reproducible software snapshot and document independent follow-up work separately.

Longer term, the research goal is a broadly evaluated spoken receipt integrity layer for multilingual voice agents. It requires more speakers, matched and randomized conditions, independent adjudication, a live retest of the revised document extraction, and further security and accessibility testing.

## Reproduce

See the [README](../README.md) for offline setup and evaluation commands, [benchmark data](../reports/benchmark.json), [adversarial review](FINAL_ADVERSARIAL_REVIEW.md), and [dataset audit](DATASET_AUDIT.md). The archived release is a research prototype, not a production dispatch service.

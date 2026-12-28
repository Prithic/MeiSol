# Sanitized Sarvam Engineering Feedback Report — Team CODEVERSE (MeiSol Business)

*All findings below are derived from reproducible live API runs on `sarvamai 0.1.52`. No confidential beta identifiers, private documentation URLs, credentials, or private audio clips are included.*

## 1. Cross-Script Alphanumeric ID Corruption (Saaras + Sarvam 105B)
- **Observed behavior:** When `saaras:v4` transcribes code-mixed Indic speech containing alphanumeric order IDs (e.g., `"B17"`) into native Indic scripts (`பி 17`, `बी 17`, `ബി 17`, `ବି 17`), downstream `sarvam-105b` structured JSON extraction corrupted the ID in 4 of 10 languages:
  - Tamil (`ta-IN`): `பி 17` → `"PO_17"`
  - Hindi (`hi-IN`): `बी 17` → `"order 17"`
  - Malayalam (`ml-IN`): `ബി 17` → `"B_17"`
  - Odia (`od-IN`): `ବି 17` → `"17"`
- **Suggested improvement:** Support an optional `preserve_latin_identifiers=true` hint in `saaras:v4` (or `keyterms` guidance for alphanumeric codes) so order/invoice codes remain in Latin script across Indic transcriptions.

## 2. Odia (`od-IN`) Pure-Script Negation Flip in Sarvam 105B
- **Controlled ablation (`2026-12-27`):**
  - Input 1 (Mayura mixed-script): `"Please B17 order-ଟି cancel କରନ୍ତୁ ନାହିଁ।"` → `sarvam-105b` returned `{"action": "cancel_order", "polarity": "negated", "identifier": "B17"}` (correct).
  - Input 2 (Saaras pure-Odia transcript): `"ପ୍ଲିଜ୍ ବି 17 ଅର୍ଡର୍ଟି କ୍ୟାନସଲ୍ କରନ୍ତୁ ନାହିଁ।"` → `sarvam-105b` returned `{"action": "cancel_order", "polarity": "affirmative", "identifier": "17"}` (**negation flip + dropped prefix**).
- **Suggested improvement:** Strengthen post-training on pure Odia-script negation (`କରନ୍ତୁ ନାହିଁ`) in structured JSON extraction tasks.

## 3. Mayura (`mayura:v1`) `modern-colloquial` Hindi No-Op
- **Observed behavior:** Translating `"Please confirm before I cancel order B17."` with `source_language_code="en-IN"`, `target_language_code="hi-IN"`, `mode="modern-colloquial"` returned the source English text unchanged (`"Please confirm before I cancel order B17."`), whereas `"Please do not cancel order B17."` translated cleanly into Devanagari (`"Please B17 का order cancel मत कीजिए।"`).
- **Suggested improvement:** Ensure `modern-colloquial` consistently outputs the requested target script for short transactional imperatives.

## 4. Spoken receipt test for engineering review

Use a fictional readback such as “Warning, send fifteen pieces for B17, not fifty.” Compare it with a matched affirmative and a stop instruction. Randomize synthesis order, hold the script and playback conditions constant, and log each failure. Score exact ID, intended quantity, excluded quantity and decision separately. Preserve raw transcripts for restricted error review with consent.

A round-trip mismatch alone cannot identify the failing component. Have blinded listeners transcribe each critical field before seeing a reference. Compare their responses with the recognizer on the same clips. Flag cases where listeners and recognition disagree for manual review. No confirmed human results or cleared private comparisons are available for publication.

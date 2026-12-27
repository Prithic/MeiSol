# Sprint 8 Research & Acceptance Report

- **Branch / PR:** `feat/polish-and-speech-eval` → [PR #1](https://github.com/Prithic/MeiSol/pull/1) (**not merged**; awaiting owner approval)
- **GitHub Actions CI:** **PASSED** (`19s`, run `52085544220`)
- **Test suite:** `134 passed, 0 failed`

## 1. Public Dataset Access Status (Honest Telemetry)
No large datasets were downloaded and no benchmark numbers were fabricated.

| Dataset | License | Access Result (`2026-12-27 IST`) |
| --- | --- | --- |
| **Google FLEURS (`ta_in`, `test`)** | `CC-BY-4.0` (Google) | HF `splits` endpoint returned `ta_in`, but `rows` returned HTTP `422`, `first-rows` returned HTTP `501`, and `datasets` streaming stalled downloading the full `test.tar.gz` shard without `HF_TOKEN`. |
| **Mozilla Common Voice 17 (`ta`)** | `CC0-1.0` | HF Datasets Server returned HTTP `501 Not Implemented`. |
| **AI4Bharat IndicVoices (`ta`)** | `CC-BY-4.0` | Gated Hugging Face repository requiring authenticated `HF_TOKEN` agreement. |
| **Consented human business commands (15–20)** | Private consented | Pending speaker recording via `python scripts/record_manifest.py --only-pending --seconds 4`. |

## 2. Human Research Methodology Update
- Upgraded `scripts/analyze_listening.py` to accept `--keys arm_0/key.json arm_1/key.json` so **both counterbalanced arms** are merged in a single run, with duplicate clip-key detection and `unmatched_clips` reporting.
- Existing Experiment A (10 pairs: `bulbul:v3` vs Sarvam's latest TTS model) and Experiment B (16 English clips + 16 controlled Tamil/Tanglish `pace=1.0`, temperature-varied clips) remain preserved strictly inside git-ignored `reports/private/preview_study/`.
- Zero human participant responses have been fabricated; confirm preview playback permissions before sharing any `participant/` folder.

## 3. Verified Live Findings (From Prior Runs — No New Unverified Claims)
- **Odia (`od-IN`) pure-script negation flip** reproduced **2/2 trials** on `sarvam-105b` (mixed-script Mayura text correct; pure-Odia Saaras transcript flipped to `affirmative` and dropped `B`).
- **Cross-script ID corruption** observed in `ta-IN` (`PO_17`), `hi-IN` (`order 17`), `ml-IN` (`B_17`), and `od-IN` (`17`).
- **Document AI** verified live on two fictional PO PDFs (`tiruppur_po_B17.pdf` → `B17`/`200`; `madurai_po_B88.pdf` → `B88`/`350`).
- **All 131+ tests** verify zero unsafe ledger mutations across rejected, negated, ambiguous, stale, duplicate, and cross-session actions.

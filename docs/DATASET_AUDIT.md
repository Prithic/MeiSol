# Public Tamil Speech Dataset Audit

*Audited 2026-12-27 IST before downloading any audio. Zero large datasets were downloaded.*

| Dataset | Source | License | Access | Transcripts | Suitability for MeiSol |
| --- | --- | --- | --- | --- | --- |
| **AI4Bharat IndicVoices** | `ai4bharat/IndicVoices` (Hugging Face) | **CC-BY-4.0** (attribution required; commercial OK) | Gated (auto-approval on HF) | Human-verified natural & extempore Indic speech | **Best for natural Tamil STT baseline** (WER/CER across accents, background noise) |
| **AI4Bharat Kathbath** | `ai4bharat/Kathbath` (Hugging Face) | **CC-BY-4.0** / CC0 packaging | Gated (auto-approval on HF) | Read-speech reference transcripts | Clean read Tamil speech baseline; less natural code-switching |
| **Mozilla Common Voice (Tamil)** | Mozilla Data Collective | **CC0-1.0** (public domain) | Open download | Crowd-validated read sentences | Good zero-restriction Tamil baseline; limited business domain terms |
| **Google FLEURS (`ta_in`)** | `google/fleurs` (Hugging Face) | **CC-BY-4.0** (attribution required) | Open download | Parallel translated read sentences | Clean benchmark for cross-language comparability (`ta_in`, `hi_in`, `en_in`) |

## Recommended Small Subset Strategy (No Giant Downloads)
1. **Natural Tamil STT baseline (separate from business commands):** Stream **20–30 utterances** from `ai4bharat/IndicVoices` or `google/fleurs` (`ta_in` test split) with verified reference transcripts — **do not** mix with business-command accuracy scores.
2. **Domain-specific business commands (consented human audio):** Collect **15–20 genuine recordings** locally via `python scripts/record_manifest.py --only-pending --seconds 4` (saved strictly under git-ignored `recordings/private/`) covering Tamil/Tanglish contextual queries, alphanumeric IDs (`B17`, `B70`, `B71`), quantities (`15`, `50`, `500`), negation, and contrastive corrections.
3. **Budget gate:** Inspect remaining Sarvam credit balance and application quota before running batch inference across >20 audio clips.

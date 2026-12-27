# Consented Human Speech & Blinded Listening Protocol

*Status: Ready for operator-supervised collection. Zero participant responses have been collected or fabricated.*

## 1. Human Speech Collection (3+ Speakers, 15–20 Utterances)

**Languages:** English (`en-IN`), Tamil (`ta-IN`), and Tanglish (code-mixed Tamil-English).

**Required command:**
```bash
python scripts/record_manifest.py --only-pending --seconds 4
```

**Collection rules:**
1. Obtain explicit informed consent from each speaker before recording.
2. Save raw WAV files strictly inside git-ignored `recordings/private/<case_id>.wav`.
3. Never commit raw audio or personally identifiable metadata to Git.
4. Freeze intended `reference_intent` labels in `data/eval_manifest_v1.json` **before** running ASR/LLM inference.
5. Tag each record with its exact provenance (`human_recorded` vs `synthesized_audio` vs `injected_fault`).

**Target utterance mix per speaker:**
- Valid affirmative dispatches (`"Dispatch 15 pieces for B17."`, `"B17 order-la 15 pieces dispatch pannunga."`)
- Single-order queries + contextual follow-ups (`"B17-la evlo pieces remaining irukku?"` → `"Athula 15 pieces dispatch pannunga."`)
- Negated commands (`"Don't dispatch order B17."`, `"B17 ஆர்டர் அனுப்பாதீங்க."`)
- Contrastive corrections (`"Not 50, send 15."`, `"Dispatch 15 pieces, not 50, for B17."`)
- Ambiguous / conflicting quantities (`"Dispatch 15 or 50 pieces for B17."`, `"Dispatch 500 pieces for B17."`)

**Metrics reported separately from synthetic/injected runs:**
- Critical-field preservation (order ID, quantity, polarity)
- Correct task completion (exact state transition vs frozen reference)
- Clarification frequency and false blocks
- Unsafe simulated execution count (must remain `0`)

## 2. Experiment B — Blinded Neutral vs Expressive Receipt Evaluation

**Prerequisite:** Confirm private preview terms permit sharing generated audio with supervised study participants before distributing any participant folder. Publicly refer to the preview only as **"Sarvam's latest TTS model."**

**Workflow:**
1. Place the 8 matched same-voice recordings (`0-neutral.wav`, `0-expressive.wav` … `7-neutral.wav`, `7-expressive.wav`) under git-ignored `reports/private/preview_study/delivery/`.
2. Run:
   ```bash
   python scripts/listening_form.py
   ```
3. Distribute only the randomized `participant/` folder containing opaque `.wav` filenames and `listen.html` (never the operator `key.json` or parent directory).
4. Participants play each clip privately and record:
   - Decision (`Approve` / `Reject` / `Unsure`)
   - Order ID heard
   - Quantities heard (including rejected alternatives)
   - Action and negation in their own words
   - Confidence (1–5) and Clarity (1–5)
   - Elapsed decision time (starts at playback, ends at decision selection)
5. Score downloaded anonymous `responses-*.json` strictly against `key.json` and source scripts. Record any failed TTS generation attempts separately.

# Consented Human Speech & Blinded Listening Protocol

*Status: Ready for operator-supervised collection. Zero participant responses have been collected or fabricated.*

## Quick owner pilot

1. Obtain consent. Record three to five separate WAVs locally under ignored recordings/private/ using fictional details. Try “B17-la evlo pieces remaining irukku?”, “Athula 15 pieces dispatch pannunga”, “B17 ஆர்டர் அனுப்பாதீங்க”, “B17க்கு 15 பீஸ் அனுப்புங்க” and “Not 50, send 15”. Keep the first query as context for follow-ups. Count this pilot separately from the full benchmark.
2. With approved spend only, record one continuous local live take showing the microphone, transcript, buyer, approval and ledger. Hide credentials. If unavailable, label typed footage offline.
3. Confirm private playback rights first. Use headphones in a private setting. With permission and listener consent, alternate anonymous participants between the two blinded arms. Keep keys away from participants. Save one response file per person privately. Do not upload clips or responses.
4. Run scripts/analyze_listening.py with both operator key files after --keys and response files after --responses. Report participants, valid trials, missing trials, exact ID and quantity counts per denominator. Grade meaning independently before revealing the arm. Keep inconclusive and failed trials visible.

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

## 2. Blinded Tamil and Tanglish study

Obtain written playback permission and individual consent first. Keep study materials private. Do not prime listeners with the public challenge or the intended task.

1. Use the latest two matching arm folders in ignored `reports/private/preview_study/delivery_ta/`. To rebuild offline, run `python scripts/generate_experiment_b_ta.py --forms-only`. Omitting the flag runs metered generation. The offline mode checks existing clips against keyed copies. Retain older arms separately.
2. Alternate listeners between arms. Open only the new arm’s `participant/listen.html` on the operator’s device. The key stays one directory above. This is supervised visual blinding. Task prompts exist in the local page source.
3. Listen through the full clip. Enter the ID, all quantities in order, action and negation, confidence and clarity. Enter “unsure” for missing text. Lock answers before viewing the intended task. Approve only if the spoken receipt matches that task. Reject mismatches or choose Unsure. Save the anonymous file privately.
4. Eight trials per listener cover 15 versus 50, B17 versus B70, hold versus dispatch, warnings and code-mixed corrections. The two legacy style labels denote temperature settings only. They do not establish expressive delivery.
5. Run `python scripts/analyze_listening.py --keys ARM0/key.json ARM1/key.json --responses RESPONSE1.json RESPONSE2.json` with actual private paths. Verify one file per listener. Report raw listener counts, valid trials, missing and excluded data, correct counts and denominators. Time includes transcription, replays and task review. Independently grade meaning before unblinding. Digit matching is a proxy.

No confirmed responses. No human accuracy, preference or efficiency estimate.

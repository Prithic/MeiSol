# Judge walkthrough · CODEVERSE

**MeiSol catches changed instructions before a multilingual voice agent changes an order.**

A Tiruppur operator says “Order B17 cancel pannadheenga” (please do not cancel B17). A dropped negative reverses the job. MeiSol compares the proposal with the transcript and purchase order, shows the consequence on a disposable copy, and asks for approval of a verified change. Every order is fictional.

## 15 seconds

0–4s · Show the Tanglish sentence and explain the deliberate polarity flip.
4–10s · Click Try a missed negation. Point to CANCELLED beside ACTIVE.
10–15s · Show the blocked receipt and unchanged three pieces.

## 80 seconds

- 0–15s · Run the short opening. Say “This error is injected so you can reproduce it.”
- 15–30s · Click Test the 200-piece limit. The text and proposal agree on 500. The PO blocks it. Show 500 on the copy and 3 in the desk.
- 30–48s · Click Review a valid update. Read back B17, 15 pieces. Point to the unchanged 3, then Confirm Exact Action. Show 15 and export JSON.
- 48–62s · Explain the private test question. Can someone distinguish 15 from the rejected 50 and retain B17? Show a fictional response sheet only. Human results pending. Do not play restricted audio.
- 62–80s · Explain that an incorrect transcript can fool the checker. Show the receipt, then describe independent annotation and human review. Close on the state transition.

## Technical walkthrough

Follow scripts/serve_inspector.py from verify to compare_copy and the PO check. Inspect src/meisol/pipeline.py and contracts.py for the authorization boundary. Replay tests/test_production_acceptance.py and explain stale challenges. Open reports/benchmark.json and compare identical supported subsets. The HTTP desk requires approval for all supported affirmative mutations. The older research harness uses risk-based confirmation and does not measure this desk policy. Demo presets supply proposals. Live mode requires separate operator configuration.

## Before submitting

- Check Discord final form, Beta eligibility, team, repository visibility and deadline. Target Dec 29 at 20:00 IST.
- Verify offline demo from a clean browser over HTTPS after approval. Keep a video fallback for cold starts.
- Review source and video for secrets, audio and consent. Share private findings only through approved channels.
- Verify captions, mobile playback, limit and valid update. Include evidence links and remaining limitations.
- Optional updates: show the regression caught after 104 passing tests, then the paired Tanglish demo. Avoid unsupported claims. Submit specific feedback separately.

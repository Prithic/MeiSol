> Historical checkpoint. See the [current branch review](docs/FINAL_ADVERSARIAL_REVIEW.md) for updated evidence.

# Independent engineering audit
Baseline: e0e2820c891a7b5c0ae69635af28ffa982467c5d, main, clean working tree before audit. 104 tests passed with python -m pytest -q. Remote HEAD lookup failed due to DNS; local tracking status does not establish current remote HEAD. No AGENTS.md found in repository.

## Findings before remediation

| Priority | Location | Evidence and impact | Remediation |
| --- | --- | --- | --- |
| P0 | scripts/serve_inspector.py:507-530 | HTTP verify of B17 quantity 500 returns BLOCK yet changes stored quantity to 500. Existing acceptance checks response only. New test test_po_block_never_mutates_order fails. | Evaluate PO policy before invoking execution. |
| P1 | scripts/serve_inspector.py:137-147 | Caller-chosen syntactically valid session IDs create sessions. Enables fixation and unbounded churn of LRU entries. | Only accept issued sessions for protected endpoints. |
| P1 | scripts/serve_inspector.py:322-340 | Audio endpoint uses path token alone without verifying requesting session. | Require matching issued session. |
| P1 | scripts/serve_inspector.py:624-640 | bool conversion accepts nonempty strings as confirmation. | Require a JSON boolean. |
| P1 | scripts/serve_inspector.py:410-435, 622-631 | Optional Dictate and translation plus TTS can each make multiple upstream calls per budget charge. | Charge each upstream request separately. |
| P1 | scripts/serve_inspector.py:233-235 | Untrusted forwarded IP determines rate limit key. | Use trusted peer unless proxy trust is explicitly configured. |
| P2 | src/meisol/experiments.py:66 onward | Confirmation uses oracle labels; unsupported actions skipped. Counts cannot establish human safety. | Report denominators and provenance per condition. |

## Architecture and evidence
The HTTP server serves inspector/index.html and a session-local fictional order store. Saaras produces a transcript, Sarvam 105B proposes an action, contracts.py checks critical fields and authorization, and simulator.py mutates fictional state. Document constraints are applied in the HTTP layer. Mayura and Bulbul provide optional read-back, Prism is advisory. The Python package also supports text-only tests and evaluation.

The existing HTTP acceptance suite covers confirmation replay and concurrent requests, but checks PO response without checking persisted state. The application is simulation-only. Transcript consistency cannot establish original spoken intent.

## Release boundaries
Dockerfile copies selected sources and excludes local env files via .dockerignore. Docker execution, browser acceptance, live APIs and public hosting require separate verification. No private configuration was read. Official hackathon page confirms 90% judging and 10% leaderboard; it also describes public repositories and daily commits. No submission or hosting changes authorized here.

## Release review and reproducibility

Remote HEAD was subsequently verified against the baseline. The initial DNS and Docker access failures were resolved with host execution. The original container on 8765 is unchanged. The audited image runs on 127.0.0.1:28767 with internal PORT 9100. Checked non-root UID, absence of *.env under /app, no API key in the review container, and health reporting offline with zero calls. This is a limited inspection. No dependency advisory clearance or public HTTPS test.

### Changes and tests

Run python -m pytest -q (108 passed). The new PO test failed before the fix with 500 instead of 3. Business policy now blocks before mutation. The HTTP layer accepts only issued sessions, binds audio to the session, removes bearer IDs from exported fields, validates confirmation booleans and versions, and issues fresh random challenge keys for verified cancellations. Ambiguity has no approval button. Response rendering escapes untrusted findings and receipts. Demo mode prohibits live calls. Multi-call paths reserve application calls up front. Failures may consume reservations and SDK retries are outside this counter. Rate limiting uses the socket peer so reverse proxies may share a limit.

Run python scripts/browser_acceptance.py with websocket-client installed and CHROME_PATH pointing to Edge or Chrome. Edge passed normal pending, negation, wrong ID, PO overage and ambiguous quantity. All left B17 active at 3. Confirming cancellation changed the status and showed ALLOW. Desktop and 390 CSS pixel mobile-width captures are in reports/screenshots. The in-app browser independently showed BLOCK, unchanged quantity 3 and the 500-piece receipt. HTTP tests cover expiry, duplicate confirmation, isolation, export and exhausted budget. The quota test now explicitly stubs key availability. Microphone permission, real upload, playback, keyboard-only use, actual mobile devices and download UX remain unverified.

### Measurement

Run python scripts/run_eval.py. The original 46 rows include 23 injected cases. Filtering once before comparing conditions leaves 40 supported rows and 10 reference-positive opportunities. Full and stratified counts are in reports/benchmark.json. Unprotected had 21 unsafe changes and 9 correct completions. Conventional had 0 and 9 with 40 prompts. MeiSol had 0 and 8 with 14 prompts. Both guarded conditions use an idealized answer derived from the label. Conventional asks even for negations, so this comparison favors MeiSol on prompt count. Baseline proposals copy reference fields. These are controlled contract tests and do not measure speech accuracy. A wrong proposal is scored against an exact binding and an actual simulated change. The simulator supports only cancellation, confirmation and quantity updates. Missing action support, same-value updates and unresolved proposals limit completion. The evaluation excludes the HTTP PO policy.

README records prior synthesized Tamil, Hindi, Telugu, Kannada, Malayalam, Bengali, Gujarati, Marathi, Odia and Punjabi trials. Five clarified and five blocked on one negated example. Some correct extractions were blocked. The reported Odia flip is a useful demonstration. Native human validation remains open for all ten. No new live calls or human outcomes are claimed. Ambiguous units, implicit corrections, transliterated IDs and mixed instructions still require a larger independently labeled corpus.

### Human study

Use python scripts/record_manifest.py --only-pending --seconds 4 with informed consent, a private storage location and separately agreed permission before any transcription service. Have a second reviewer annotate original meaning before inspecting machine output. Keep natural outputs separate from injected faults. Record false interventions and missed completions per language.

The earlier paired TTS experiment always ran the public voice first, used substring matches, and measured conversion before decoding and STT. Different voices and availability can confound latency. New study runs alternate order and compare ordered digit sequences including extras. Two repeats require --repeats 2 --max-calls 80 for ten pairs, excluding SDK retries. No new study run. This still misses lost letter prefixes and negation. Review the preview agreement before participant access or publication. Run python scripts/prepare_blinded_listening.py locally only when permitted. It creates randomized opaque participant filenames in a fresh private folder. Keep the key with the operator. Obtain consent, have listeners independently record heard ID, instruction and quantities before rating clarity, then score against source scripts. Do not distribute the parent directory. Historical numeric comparisons were removed from the public demo pending clearance.

### Deployment and priorities

1. High impact, low effort. Show blocked 500 versus authorized 200, then successful B17 cancellation and receipt. Keep offline mode for judges.
2. High impact, medium effort. Collect human recordings and blinded listening evidence before expanding model coverage.
3. Medium impact, higher risk. Before live hosting, enforce strict schemas, audio format and duration validation, bounded workers and timeouts, session issuance throttling, trusted proxy configuration, translation fidelity checks and a durable upstream budget. Review dependencies and verify private terms. Session state and quotas reset on restart. No production security sign-off.
4. Optional. Use a Voice Agents tool for proposal-only verification after approval. Token Factory lists Prism so category overlap is possible. Content Studio could provide training voiceovers. Cowork review routing remains unverified. No authenticated use of these extensions or additional leaderboard credit was established. Existing Saaras, 105B, Mayura, Bulbul, Dictate, Document AI, Prism and Sarvam's latest TTS model are historical reports with code paths, not fresh authenticated checks.

Build with docker build -t meisol-inspector:review . and run docker run --rm -p 127.0.0.1:28767:9100 -e PORT=9100 meisol-inspector:review. After owner approval, connect the reviewed revision as a Render Blueprint using render.yaml. Keep DEMO_MODE true and omit API credentials. Verify HTTPS /health, /api/po and both demo flows from an independent browser. Render Free sleeps after 15 idle minutes, can take about one minute to wake, and includes 750 workspace hours monthly. Review bandwidth, build limits and spending settings. No cloud resource created.

Judges account for 90%. The strongest evidence is observable state before and after verification. ChaosVoice publicly describes a TTS shield and before/after examples. MeiSol demonstrates business policy and human authorization. No reliable comparison established for SvaraTrace, BhashaBench or Director's Cut Lab. Avoid superiority claims.

Sources: [rules](https://www.sarvam.ai/year-end-hackathon), [Render](https://render.com/docs/free), [Voice Agents](https://docs.sarvam.ai/voice-agents/introduction), [Token Factory](https://www.sarvam.ai/token-factory/models), [Content Studio](https://docs.sarvam.ai/creative/studio-overview), [ChaosVoice author](https://www.reddit.com/r/SarvamAI/comments/1yt6p2g/chaosvoice_for_the_sarvam_yearend_hackathon_beta/).

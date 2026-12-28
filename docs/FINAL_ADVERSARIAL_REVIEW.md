# Final adversarial review

Baseline b591a7c on PR 1. Remote matched. CI test passed (run 52130916545), CodeRabbit skipped, local pytest 135 passed. Existing modified desktop and mobile captures and untracked render_demo_mp4.py belong to the owner. Do not stage them. Reports are hypotheses until checked.

|Severity / classification|Evidence at reviewed revision and expected behavior|
|---|---|
|P0 runtime confirmed|business.py 117–176, 316–318. Fresh Desk.operate command for each row below. A verb anywhere admits unrelated words, then a generated English sentence hides them. Expect no approval for the first eleven.|
|P0 code-inspection confirmed|business.py 313–316 silently switches active IDs. Query B17 then send for B70 or B71. Require deliberate reselection. No context can recover an ASR error on its own.|
|P1 runtime confirmed|business.py 103–117 misses attached Tamil suffix and anuppu. Expect explicit review for the last two.|
|P1 code-inspection confirmed|business.html 112–117, 191–219. Contextless chip, unsupported guarantees, no original transcript, English-only offline voice. Require contextual cue and visible fallback.|
|P1 code-inspection confirmed|serve_inspector.py 108–153. LRU eviction after 100 sessions, no idle expiry, unbounded IP keys. Recover without replay.|
|P1 code-inspection confirmed|eval_business_18.py approves only label matches and checks B17 alone. Inject wrong recognized ID and attempt every staged approval in a disposable desk.|
|P1 code-inspection confirmed|analyze_listening.py skips unmatched clips but lacks consent and denominator controls. Validate each response before aggregation.|
|P1 owner decision required|README, feedback, video research card contain aggregate early-access comparisons. No confirmed permission. Withhold pending written clearance.|
|P2 intentional limitation|Offline demo, device speech availability, proxy shared limits, process-local budget, small samples and no customer validation. No live inference authorized.|
|P2 hypothesis requiring validation|Production contention, cold start severity, real-world false blocks and listener comprehension. No public load tests.|
|P2 disputed|Old PO mutation remains fixed in regression tests. A staged action is not execution. The CER objection needs repository normalization.|

## CONDITIONAL GO for offline review

Hold submission and video release. The desk shows why a changed instruction matters. The separate lab tests authorization. Whether listeners hear the right order, quantity and warning remains open.

Use a fresh Desk for each command, one session and a 120-second approval window. Check the review before any decision. No baseline proposal was authorized. Replay with tests/test_final_review.py.

|Input|Before|After|
|---|---|---|
|Don’t send 15 pieces for B17|staged|No dispatch. A negative instruction was detected.|
|Dispatch 15 pieces for B17 illa|staged|No dispatch. A negative instruction was detected.|
|B17 ku 15 pieces anuppunga venda|staged|No dispatch. A negative instruction was detected.|
|anuppunga B17 15 pieces venaam no send|staged|Ambiguous wording. Please clarify whether to dispatch or hold.|
|ரத்து செய் B17 15 அனுப்பு|staged|Hold and cancellation are unsupported. No dispatch.|
|Hold B17, send 15|staged|Hold and cancellation are unsupported. No dispatch.|
|If payment comes, dispatch 15 pieces for B17|staged|No dispatch. Use a direct instruction in pieces, e.g. Dispatch 15 pieces for B17.|
|Dispatch 15 pieces for B17 tomorrow|staged|No dispatch. Use a direct instruction in pieces, e.g. Dispatch 15 pieces for B17.|
|B17 status 15 pieces dispatch aacha|staged|No dispatch. Use a direct instruction in pieces, e.g. Dispatch 15 pieces for B17.|
|Dispatch 15 பெட்டி for B17|staged|No dispatch. Use a direct instruction in pieces, e.g. Dispatch 15 pieces for B17.|
|Dispatch 15 sets for B17|staged|No dispatch. Use a direct instruction in pieces, e.g. Dispatch 15 pieces for B17.|
|B17க்கு 15 பீஸ் அனுப்புங்க|rejected|Dispatch 15 pieces for order B17? 145 pieces will remain.|
|B17 ku 15 piece anuppu|rejected|Dispatch 15 pieces for order B17? 145 pieces will remain.|

## Resolution register

|Issue and status|Change, reproduction and remaining exposure|
|---|---|
|P0 grammar and circular check · repaired for tested inputs|src/meisol/business.py consumes a complete supported form. Ambiguity, unsupported units, conflicting verbs and malformed IDs fail closed in the probes. Explicit corrections retain the excluded quantity. Pending receipts separate original, normalized text, interpretation, remaining quantities and proposal. Approval reparses the original against bound context. This checks internal consistency only. Number words, native-script IDs and many natural variants remain unsupported.|
|P0 wrong valid ID · mitigated|Select B17 then send for B70 or B71. Previously either could switch silently. Both require a remaining query and repeated command. Wrong first IDs and mistaken query selections still need operator review.|
|P0 approval and PO · regression verified|tests/test_sprint6_acceptance.py covers concurrent approval (one success, one rejection), cross-session and stale version. tests/test_final_review.py covers altered quantity, expiry and new 12-piece B88 PO blocking 13. Approved PO replacement can redefine limits. No document authenticity guarantee.|
|P1 UI · locally verified|inspector/business.html hides contextual action until selection and shows original input. Offline English playback needs an available local voice. Tamil selection shows text fallback. Cancellation and cached extraction are labeled. The verification heading refers to syntax and order checks.|
|P1 sessions · mitigated|scripts/serve_inspector.py caps 100 sessions and prunes after 30 idle minutes on access. Tests force eviction and expiry. Browser 401 starts fresh without replay. Per-desk locks serialize ledger updates. In-flight work can outlive eviction. State is disposable. Audio cleanup is best effort. Shared lab locks remain.|
|P1 limits · mitigated|Rate map bounded to 1024 keys, tested at cap one. Socket timeout 15 seconds. Headers restrict framing, caching, MIME sniffing and referrers. Inline content remains allowed. Proxy clients can share quotas. Forwarded headers are untrusted. Budgets reset per process. No production traffic or billing guarantee.|
|P1 uploads · partial|Size checks alone missed silent WAV. Tests cover zero PCM, unsupported and corrupt bytes. WebM marker checks cannot exclude compressed silence or crafted media. PDF header, trailer, startxref and encryption checks are preliminary. Offline extraction uses the exact fixture. Mocked live classification rejects absent, false or nonboolean PO flags. Live schema compatibility, adversarial resistance and accuracy remain unverified.|
|P1 evaluation · corrected|scripts/eval_business_18.py formerly approved only expected matches. Every proposal now gets simulated approval on an isolated desk. Checks include all orders, history and version. Injected B70 dispatch for the negative case registers unsafe staging and execution. Literal ID, digit and polarity markers and message fragments are proxies. Six reference texts passed with zero unsafe outcomes. All 18 recordings absent. No speech estimate.|
|P1 listening · tooling tested|scripts/analyze_listening.py accepts both Tamil arm keys. Synthetic fixtures cover consent and duplicates. Missing counts use arm size. One file per listener assumed. Literal ID and digit sequences need manual review for variants. Warning and negative decisions are proxies. Blindly grade free text separately. Timing includes playback and replays. No confirmed participants.|
|P1 disclosure · owner decision|Permission for aggregates and playback unverified. Removed comparative results from candidate documentation. Previous commits retain them. No rewrite. Ten fixed-order pairs confound latency with call order and synthesis with recognition. No human intelligibility conclusion.|
|P2 CER dispute · reproduced|tests/test_final_review.py uses repository normalization on ten stored IndicVoices pairs. Macro WER/CER 0.3710/0.0911, pooled 0.4081/0.1057. General Tamil only. The separate Odia finding concerns public transcription and intent extraction.|
|P2 policy tradeoff · confirmed|reports/benchmark.json and lab contracts. On 40 supported synthetic cases with oracle decisions the risk policy uses 14 prompts vs 40 and completes 8 vs 9. Tamil cancellation ta-03 lacked recognized action and ID evidence. Both recorded zero unsafe executions in this subset only.|
|P2 reproducibility · local pass|Pinned sarvamai 0.1.54a1. Clean Python 3.11 install with dev and browser extras, editable refresh, pip check clean and 143 tests passed. Dataset extra and private SDK behavior untested. CI covers Linux pytest only. See PR checks for remote status.|
|P1 video · hold|Local draft duration 102.895 seconds by ffprobe. Old generator has stale counts and uncleared comparisons. No complete audiovisual approval. Owner pipeline and captures preserved. New storyboard is a target only.|

## Acceptance and handoff

Run README commands. Headless Edge at 1440×1000 and 390×844 passed fresh selection, cached PO review and decline, Tamil fallback, negation, limit, approval, buyer preview and 401 recovery. Lab checks also passed. Captures are in ignored reports/private/review-browser. No physical phone, live mic, restricted playback, paid inference, hosted candidate verification or public load test.

Local tracked-file and reachable history patch scans checked three configured values and common token, private-key and signed URL patterns with zero matches. No tracked local env, WAV, MP4, WebM, MP3 or PEM found. Binary history and unknown secrets are outside this targeted scan. CI does not run it.

1. AGY should rebuild from the reviewed branch, update the video generator and captions, omit private comparisons, label offline footage, time and watch the export. Retest the deployed revision after owner approval.
2. Prithic should confirm beta permissions and track requirements, address historical disclosure, authorize any spend and obtain consent before recording or listening tests. Report missing data if unavailable. Decide licensing, merge, deployment and submission separately.

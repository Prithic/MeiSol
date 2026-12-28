# Judge walkthrough · CODEVERSE

Can Indian-language AI reliably communicate safety-critical business instructions and spoken confirmations?

1. Open the reviewed branch in offline mode. Select **B17 remaining?** and show 40 of 200 dispatched.
2. Choose **Dispatch 15 from selected order**. Compare the transcript with the proposal. Show the unchanged ledger, approve once, then show 55 dispatched and 145 left. Preview the buyer note. No message goes out.
3. Try **Block negation (Tamil)** and **Test 200-pc limit**. Neither should offer approval. Type “Send 15 pieces for B70” while B17 is selected. Explain the conflict and deliberately select B70 with “B70 remaining?”.
4. Show the cached PO review. Explain that a plausible transcription error still needs operator review. Device speech is optional. No live provider is involved.
5. In **Under the Hood**, label injected faults explicitly. Compare synthetic completions (8 vs 9) and prompts (14 vs 40). Explain the missed Tamil cancellation. Ask how listeners distinguish 15 from 50. Human results are pending.

## Before submitting

- Check Discord final form, Beta eligibility, team, repository visibility and deadline. Target Dec 29 at 20:00 IST.
- Verify offline demo from a clean browser over HTTPS after approval. Keep a video fallback for cold starts.
- Review source and video for secrets, audio and consent. Share private findings only through approved channels.
- Verify captions, mobile playback, limit and valid update. Include evidence links and remaining limitations.

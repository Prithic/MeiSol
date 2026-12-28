# Swap & Cheer — 5-Minute Independent Usability Test

**Project:** MeiSol Business (மெய்ச்சொல்) · **Team:** CODEVERSE · **Demo:** https://meisol-inspector.onrender.com/ *(offline safe mode — fictional orders only)*

## Consent Note (Read First)
> *"This is a fictional order-desk prototype. No real orders or payments are involved. Please share what feels clear, confusing, or missing. We won't record your name or personal data unless you choose to share feedback."*

## 5-Minute Tasks (Let the tester drive — do not hint!)

1. **First impression (30s):** Open the link. Ask: *"In one sentence, what does this app do? Does it look live or offline?"*
2. **Check remaining stock (45s):** *"Find out how many pieces are left on order B17."*
   - Note whether they click **B17 remaining?** or type it, and whether the answer (`160 pieces remaining`) is clear.
3. **Dispatch 15 pieces (60s):** *"Using the order you just checked, send 15 pieces."*
   - Ask before approving: *"What exactly will change if you click Approve? Did anything change yet?"*
   - Then let them click **Approve dispatch** and check if they notice `40/200 → 55/200` and the KPI update.
4. **Catch a bad instruction (60s):** *"Try sending 500 pieces for B17, or try the Tamil negation button."*
   - Ask: *"Did the order change? Is the reason clear?"*
5. **Wrap-up (60s):**
   - *"What is the single most confusing label or step?"*
   - *"If you ran a small dispatch desk, what would stop you from trusting this?"*

## Observation Sheet (Leave Blank Until Real Sessions Occur)

| Tester # | Device (Desktop/Mobile) | Understood offline mode? (Y/N) | Completed B17 → 15 dispatch? (Y/N) | Noticed no change before Approve? (Y/N) | Understood block reason? (Y/N) | Top confusion / quote |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |

---

## Owner Quick-Guide: Continuous Genuine Tamil/Tanglish Mic Take (Local Live Mode)

Run locally with `DEMO_MODE=false` and `SARVAM_API_KEY` in `local.env` (`http://127.0.0.1:8765`), confirm `live_key_configured: true` on `/health`, and record **one continuous take**:
1. *"B17-la evlo pieces remaining irukku?"* → check transcript & `160 pieces remaining` + active context `B17`.
2. *"Athula 15 pieces dispatch pannunga."* → verify original instruction & pending receipt (`40 → 55`, `145` remaining).
3. Click **Approve dispatch** → verify `55/200`, `Receipt #1`, and KPI update.
4. *"Dispatch 500 pieces for B17."* → verify blocked with zero ledger mutation.

*Keep any live transcription error as honest evaluation evidence. Never label preset/typed text as live Saaras transcription.*

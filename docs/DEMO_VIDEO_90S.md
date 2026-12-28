# MeiSol Business — Day 3 90-Second Demo Video Plan

- **Target format:** `1920×1080` landscape, `30 FPS`, H.264/AAC MP4
- **Output path (local only — do not upload without owner approval):** `reports/private/demo/meisol_day3_demo_90s.mp4`
- **Integrity rule:** Segment `18–33s` may claim live inference only with genuine Tamil/Tanglish microphone footage recorded by Prithic. Do **not** substitute synthetic speech or mocked captures as live interaction.
- **Confidentiality rule:** Never show `local.env`, API keys, `HF_TOKEN`, unreleased preview model names, private documentation URLs, speaker IDs, or restricted beta audio.

## Storyboard, Narration & Capture Checklist

| Time | Duration | Visual / Genuine Capture Source | Narration |
| --- | ---: | --- | --- |
| `00:00–00:08` | 8s | Title card (`MeiSol Business — Your business, in your language.`) + subtle textile order example (`"B17 order cancel pannadheenga"`) | *"In Tiruppur textile dispatch desks, one dropped negative or altered order ID can turn a safe voice note into an expensive mistake."* |
| `00:08–00:18` | 10s | Real capture of `https://meisol-inspector.onrender.com/` (or `http://127.0.0.1:8765`) showing Live Order Desk, 4-card KPI strip, and B17 card (`40/200 dispatched, 160 remaining`) | *"MeiSol Business puts supported command patterns, purchase-order limits, and explicit human approval between speech models and your ledger."* |
| `00:18–00:33` | 15s | **OWNER RECORDING REQUIRED:** Real microphone capture asking in Tamil/Tanglish how many pieces remain on B17, live Saaras v4 transcript, and ledger-grounded answer | *"Watch a live Tamil and Tanglish query transcribed by Saaras. MeiSol answers from the verified ledger and locks order B17 as the active context."* |
| `00:33–00:48` | 15s | Screen recording: `"Athula 15 pieces dispatch pannunga"` → buyer and quantity review (`40 → 55`, `145` remaining) → click **Approve dispatch** → KPI strip updates | *"A contextual follow-up proposes dispatching fifteen pieces. Nothing moves until the operator inspects the buyer and quantity review and clicks Approve—updating B17 atomically to fifty-five of two hundred."* |
| `00:48–00:58` | 10s | Screen recording: click **Block negation (Tamil)** (`"B17 ஆர்டர் அனுப்பாதீங்க"`) and **Test 200-pc limit** (`500` pieces) → blocked, ledger stays unchanged | *"A Tamil negation or a five-hundred-piece request against a two-hundred-piece PO is blocked immediately, with zero ledger mutation."* |
| `00:58–01:08` | 10s | Sample PO | “This offline sample uses cached fields. Check the original before accepting a purchase order.” |
| `01:08–01:22` | 14s | Public evidence only | “Ten general Tamil recordings gave a corpus word error rate of about 41 percent. For dispatch, can listeners distinguish fifteen from fifty and catch a warning? Human testing is pending.” |
| `01:22–01:30` | 8s | Closing card: `MeiSol Business (மெய்ச்சொல்)` · `Team CODEVERSE` · `Beta Testers Track` · `github.com/Prithic/MeiSol` · `meisol-inspector.onrender.com` | *"MeiSol Business by Team CODEVERSE. Preserve meaning before machines act."* |

This is a target storyboard. The existing draft exceeds 90 seconds and has obsolete evidence. Rebuild the visuals, narration and captions together. Use a labeled typed demonstration if authorized live footage is unavailable. Omit all private comparisons and audio. Verify the final duration and watch the entire export before publication.

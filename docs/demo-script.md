# The 3-minute demo

Persona: **Maria, who owns a bakery in Nicosia.** Demo data is pinned to 27 November 2026, so every
run tells the same story. The whole flow is covered by `web/e2e/demo.spec.ts` (runs in CI).

## Before going on stage

1. Open the app and reset: `curl -X POST https://<DOMAIN>/api/demo/reset`
   (locally: `curl -X POST localhost:8000/demo/reset`).
2. Reload the page; you should see "See your cash 90 days ahead".
3. Browser zoom 110–125% for the projector. Language: English (switch to Ελληνικά in step 5 if the
   room is Greek-speaking).
4. Have the backup video open in another tab: `docs/demo/tameio-demo.webm` (a paced recording of
   the real flow, made with Playwright; plays in Chrome). Re-record Sunday morning if the UI changes:
   see the note at the end.

## Script (≈ 3 minutes)

| Time | Click | Say |
| --- | --- | --- |
| 0:00 | (landing page) | "This is Maria. She runs a bakery on Onasagorou Street. Like most Cypriot small businesses, she finds out about a cash problem when a payment bounces." |
| 0:15 | **Connect Bank of Cyprus** | "She connects her Bank of Cyprus account through Open Banking: revocable consent, and no payment without her tap. Jinius brings in her invoices and supplier bills." |
| 0:30 | (dashboard fills in) | "In seconds Tameio reads six months of transactions and builds a 90-day forecast." |
| 0:40 | Point at the headline and the red dip | "It's November, and Tameio already sees February: **€8,900 short on 12 February.** The Q4 VAT payment on the 10th, a quarterly flour order on the 12th, and two customers who haven't paid." |
| 1:00 | Hover the dip | "Every euro is explained: VAT estimated from her own effective rate, the 13th salary in December, Smart Nicosia footfall data showing the Christmas market boost." |
| 1:15 | Scroll to **Tameio's plan** | "Her agents propose moves, each with its effect on the gap: chase the hotel and the café, with a polite reminder in their language and a JCC pay link; pay the flour mill five days later, still within terms; pay this week's suppliers as one Bank of Cyprus batch; set aside VAT." |
| 1:40 | Open **Preview message** on the café | "In Greek for the café, in English for the hotel." |
| 1:50 | **Approve all** | "Nothing moves without Maria. One tap." (Sandbox mode only: "The supplier batch was just signed and submitted to the Bank of Cyprus sandbox as a B2B mass payment." With demo data, say "In sandbox mode this batch goes to Bank of Cyprus as a B2B mass payment.") |
| 2:05 | Point at the chart (dashed line) | "The dip shrinks from €8,900 to under €1,000, but it doesn't disappear." |
| 2:15 | **Apply in one tap** on the Bank of Cyprus card | "So Bank of Cyprus offers to cover the rest, sized to the gap and paid out just before it. For the bank this is a qualified lending lead, at exactly the right moment." |
| 2:30 | (headline turns green) | "Cash stays above zero." Point at **Activity**: "Every action, by Maria or an agent, is in the audit log." |
| 2:45 | | "**Maria found out in December, not February.** Multiply that by Cyprus's tens of thousands of SMEs." |

## If there's time, or in Q&A: the rest of the app

Each of these takes 15–20 seconds and answers a question judges tend to ask.

| Question | Show |
| --- | --- |
| "Where do the numbers come from?" | **Cash flow**: every expected payment with its source. Add a what-if ("new oven, €4,500 on 15 January") and the overview's lowest point moves |
| "Can she spend money?" | **Can I afford it?**: type "€6,500 oven in January". The answer is "not yet", with the day it would hurt and why, and options such as splitting it |
| "What do the agents actually do?" | **Agents**: what each one watches and is never allowed to do, plus the reminders it wrote, in Greek and English |
| "What does Bank of Cyprus get?" | **Financing**: the offer's repayment schedule, the products compared, and what a lender looks at |
| "Does she have to log in every day?" | **Weekly brief**: the Monday note. **Alerts** bell: what needs her attention now |
| "Is the data safe?" | **Settings**: consent scope and expiry, disconnect, what Tameio never keeps, download my data |
| "Is this a real business?" | **Reports**: six months of her actual pattern, such as Saturdays bringing in 78% more than Tuesdays |

## If something breaks

- **Wi-Fi or sandbox down:** the demo runs on demo data (`MOCK_MODE=true`) with no network calls
  to the bank. That's the default.
- **Page stuck:** reload. State lives in the database, so you continue where you were.
- **Want to start over:** `POST /demo/reset`, then reload.
- **Total failure:** play the backup video.

## Live sandbox variant (if credentials are set up)

Set `MOCK_MODE=false`, `BOC_CLIENT_ID`, `BOC_CLIENT_SECRET` and `BOC_REDIRECT_URI` (must match
the app registration). **Connect Bank of Cyprus** then redirects to the BoC sandbox login (test user
from the portal's "How to test our APIs", section 3). Approving the batch calls the signer and
`POST /v1/massPayments` for real. Record what works in `docs/api-notes.md`.

## Re-recording the backup video

With the API and web running locally, the Playwright recording used for `docs/demo/tameio-demo.webm`
can be regenerated in about a minute. Ask Claude Code to "re-record the demo video", or record the
screen yourself while following the script above.

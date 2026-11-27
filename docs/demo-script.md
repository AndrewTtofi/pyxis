# The 3-minute demo

Persona: **Maria, who owns a bakery in Nicosia.** Demo data is pinned to 27 November 2026, so every
run tells the same story. The whole flow is covered by `web/e2e/demo.spec.ts` (runs in CI).

## Before going on stage

1. Open the app and reset: `curl -X POST https://<DOMAIN>/api/demo/reset`
   (locally: `curl -X POST localhost:8000/demo/reset`).
2. Reload the page; you should see "See your cash 90 days ahead".
3. Browser zoom 110–125% for the projector. Language: English (switch to Ελληνικά in step 5 if the
   room is Greek-speaking).
4. Have the backup video open in another tab: `docs/demo/pyxis-demo.webm` (a paced recording of
   the real flow, made with Playwright; plays in Chrome). Re-record Sunday morning if the UI changes:
   see the note at the end.

## Script (≈ 3 minutes)

| Time | Click | Say |
| --- | --- | --- |
| 0:00 | (landing page) | "This is Maria. She runs a bakery on Onasagorou Street. Like most Cypriot small businesses, she finds out about a cash problem when a payment bounces." |
| 0:12 | **Connect Bank of Cyprus** | "She connects her Bank of Cyprus account through Open Banking: revocable consent, and no payment without her tap. Jinius brings in her invoices and supplier bills." |
| 0:25 | Point at the headline, the line under it and the red dip | "It's November, and Pyxis already sees February: **€8,900 short on 12 February.** And why: this is growth, not decline. December is her best month, Fridays and Saturdays are a third of her sales and her oven can't keep up, and the quarterly flour order and VAT fall due before customers pay." |
| 0:45 | Scroll to **Pyxis's plan** | "Her agents propose moves, each with its effect on the gap: chase the hotel and the café with a polite reminder and a JCC pay link, pay the flour mill later within terms, pay suppliers as one Bank of Cyprus batch, set aside VAT." |
| 1:05 | **Approve all** | "Nothing moves without Maria. One tap." (With demo data: "In sandbox mode this batch goes to Bank of Cyprus as a B2B mass payment.") |
| 1:15 | Point at the chart (dashed line) | "The dip shrinks from €8,900 to under €1,000, but it doesn't disappear." |
| 1:25 | **Apply in one tap** on the Bank of Cyprus card | "So Bank of Cyprus covers the rest, sized to the gap and paid out just before it." Headline turns green; the chart switches to **Next 12 months**. |
| 1:35 | Point at the 12-month chart, then the **Now grow** card | "But this dip isn't decline, it's growth: her weekends and December are limited by the oven. So Pyxis doesn't stop at the bridge. The **Bank of Cyprus growth package**: a €6,500 equipment loan for a new oven, a Jinius Marketplace shop, cheaper suppliers through Jinius Tenders. **+€20,448 in year 1 after repayments. The oven pays for itself in 9 months. Repayments covered 13 times.**" |
| 1:55 | **Apply for the growth package** → **Send the application** | "One tap, a banker calls her within two days." The card scrolls back to the chart: the green line turns solid and rises to about €26,000. Point at **Everyone wins**: "For her, +€20,448. For Bank of Cyprus, new lending covered 13 times, interest income and deposits that stay. For Jinius, a new merchant." |
| 2:15 | **Ask Pyxis** → microphone, in Greek | Say: **"Πώς μπορώ να αναπτυχθώ;"** Pyxis answers with the same numbers and the apply button. (Or "Μπορώ να αγοράσω φούρνο 6.500 ευρώ τον Ιανουάριο;": "not yet" from cash, but the growth package funds it.) "In Greek, out loud. Every number comes from the same forecast." |
| 2:35 | Business → **Agents** → Activity | "Every action, by Maria, an agent or the assistant, is in the audit log, including her growth application." |
| 2:45 | | "Pyxis turns a cash squeeze into growth the bank funds. **Maria found out in December, not February.** Multiply that by Cyprus's tens of thousands of small businesses." |

If there's time, the Personal side (sidebar **Personal**: "Pyxis found **€1,914 a year** for Maria the person") is a 20-second extra.

Backup lines for the assistant (all give real answers on the demo data, EN and EL): "Who owes me money?" / "Ποιος μου χρωστάει;", "What's my lowest point?", in Personal "How should I invest €200 a month?".
If the microphone fails (noisy room, browser permission), type the question; the answer is the same.
To use Claude instead of the built-in rules engine, set `ANTHROPIC_API_KEY` and `ASSISTANT_ENGINE=claude`
in `.env`; it falls back to the rules engine after 8 seconds, so the demo never hangs.

## If there's time, or in Q&A: the rest of the app

Each of these takes 15–20 seconds and answers a question judges tend to ask.

| Question | Show |
| --- | --- |
| "Where do the numbers come from?" | **Cash flow**: every expected payment with its source. Add a what-if ("new oven, €4,500 on 15 January") and the overview's lowest point moves |
| "Can she spend money?" | **Can I afford it?**: type "€6,500 oven in January". The answer is "not yet", with the day it would hurt and why, and options such as a smaller amount, a later date, splitting it or financing |
| "What do the agents actually do?" | **Agents**: what each one watches and is never allowed to do, plus the reminders it wrote, in Greek and English |
| "What does Bank of Cyprus get?" | **Financing**: the offer's repayment schedule, the products compared, and what a lender looks at |
| "Does she have to log in every day?" | **Weekly brief**: the Monday note. **Alerts** bell: what needs her attention now |
| "Is the data safe?" | **Settings**: consent scope and expiry, disconnect, what Pyxis never keeps, download my data |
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

With the API and web running locally, the Playwright recording used for `docs/demo/pyxis-demo.webm`
can be regenerated in about a minute. Ask Claude Code to "re-record the demo video", or record the
screen yourself while following the script above.

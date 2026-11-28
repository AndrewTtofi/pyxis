# The pitch: Sunday 29 November 2026

**The organisers' rules (Pitching Template):**

- **4 minutes in total**, judges' questions included. The talk fills the 4 minutes; if questions start early, skip
  to the close.
- A short intro, then the **live demo**. Not PowerPoint-centric.
- **Don't present the team.**
- Be in the room 10–15 minutes early and test the demo on the screen before your turn.

The deck is at `/pitch` (press **n** for notes with timings) and also in `docs/pitch/Pyxis-pitch.pptx`. The full
script is in `docs/pitch-deck.md`.

| Time | Slide | Say (short) |
| --- | --- | --- |
| 0:00–0:15 | 1. Title | "Every SME in Cyprus has a bank. Almost none has a CFO. Pyxis is that CFO … it makes money for the SME, the bank and Jinius." |
| 0:15–0:45 | 2. The problem | "SMEs don't run out of profit, they run out of timing. The owner finds out when the payment bounces; the bank finds out last. 64,586 SMEs, almost none with a finance team." |
| 0:45–1:15 | 3. Solution and challenges | "A CFO in your pocket: forecasts 75 days ahead from BoC and Jinius, AI helpers prepare the fix, nothing moves without a yes, and it shows in euros what it found you." |
| 1:15–1:55 | 4. Goal, audience, business model | "Bank of Cyprus can switch it on now. Three winners, three revenue lines: €19,087 for Maria, 12× cover for the bank, €9,900 of sales for Jinius. About €490 a year per SME." |
| 1:55–2:15 | 5. Built during the hackathon | "Built here on the real APIs: 18 BoC endpoints, Jinius, Nicosia open data, web and iOS, about a thousand tests. Let me show you." |
| 2:15–3:40 | 6. **Demo** (85 s) | The side-by-side web and iPhone video (about 77 s), one line per step. If it fails, click the same path in the live app |
| 3:40–4:00 | 7. Close | "Maria found out in November, not February … The same rails work for any EU bank and any SME sector. Thank you." |

The pitch fills the 4 minutes. If the judges cut in with questions, jump to the close (**End** in `/pitch`).

**Connect Bank of Cyprus before your slot, not on stage.** Use 999999 / 112233, tick **every account**, and enter
any one-time code. That way the demo starts on Home.

If the demo runs long, skip the Greek voice question and say the growth number instead of applying. Never
cut the plan approval, the bridge or the +€19,087 line. The full click-through below (about 2–3 minutes) is
for rehearsal, the backup video and Q&A.

# The demo (85 seconds on stage; the full walk-through below)

Persona: **Maria, who owns a bakery in Nicosia.** Demo data is pinned to 27 November 2026, so every
run tells the same story. The whole flow is covered by `web/e2e/demo.spec.ts` (runs in CI).

## Before going on stage

1. Open the app and reset: `curl -X POST https://<DOMAIN>/api/demo/reset`
   (locally: `curl -X POST localhost:8000/demo/reset`).
2. Reload the page; you should see "See your cash 90 days ahead". After connecting, Home is the CFO's
   briefing ("Good evening, Maria. Here's your day."); the forecast and the plan are on **Cash flow**.
3. Browser zoom 110–125% for the projector. Language: English (switch to Ελληνικά in step 5 if the
   room is Greek-speaking).
4. Have the backup video open in another tab: `docs/demo/pyxis-demo.mp4` (also served at `/pitch/demo.mp4`,
   poster `/pitch/demo-poster.jpg`; local files, not in git: make them with the command at the end or copy them). It is the same story on the **web app and the iPhone side by side**, about
   77 seconds with captions and no sound, recorded from the real apps on demo data. Re-record Sunday morning if
   the UI changes: see the note at the end.

## Script (≈ 3 minutes)

| Time | Click | Say |
| --- | --- | --- |
| 0:00 | (landing page) | "This is Maria. She runs a bakery on Onasagorou Street. Like most Cypriot small businesses, she finds out about a cash problem when a payment bounces." |
| 0:12 | **Connect Bank of Cyprus** | "She connects her Bank of Cyprus account through Open Banking: revocable consent, and no payment without her tap. Jinius brings in her invoices and supplier bills." |
| 0:20 | (Home opens: the CFO's briefing) | "Good evening, Maria. Here's your day: cash is safe until 11 February, then it runs short; her finance team has a plan and 5 decisions are waiting for her. Collections has reminders ready, Compliance has the VAT, Procurement found cheaper flour. Every line comes from Bank of Cyprus, Jinius and Nicosia data." |
| 0:30 | **See your cash flow** (or the **Lowest point** line) | Cash flow opens with the forecast on top. |
| 0:35 | Point at the headline, the line under it and the red dip | "It's November, and Pyxis already sees February: **€4,607 short on 12 February.** The bakery makes money; this is timing, and growth, not decline. December is her best month, Fridays and Saturdays are a third of her sales and her oven can't keep up. The 13th salary takes the top off December, then the VAT and the quarterly flour order fall due before the hotel and the café pay." |
| 0:45 | Scroll to **Pyxis's plan** | "Her agents propose moves, each with its effect on the gap: chase the hotel and the café with a polite reminder and a JCC pay link, pay the flour mill later within terms, pay suppliers as one Bank of Cyprus batch, set aside VAT." |
| 1:05 | **Approve all** | "Nothing moves without Maria. One tap." (With demo data: "In sandbox mode this batch goes to Bank of Cyprus as a B2B mass payment.") |
| 1:15 | Point at the chart (dashed line) | "The dip shrinks from €4,607 to €668, but it doesn't disappear." |
| 1:25 | **Apply in one tap** on the Bank of Cyprus card | "So Bank of Cyprus covers the rest: €1,000, sized to the gap and paid out just before it." Headline turns green; the chart switches to **Next 12 months**. |
| 1:35 | Point at the 12-month chart, then the **Now grow** card | "But this dip isn't decline, it's growth: her weekends and December are limited by the oven. So Pyxis doesn't stop at the bridge. The **Bank of Cyprus growth package**: a €6,500 equipment loan for a new oven, a Jinius Marketplace shop, cheaper suppliers through Jinius Tenders. **+€19,087 in year 1 after repayments. The oven pays for itself in 9 months. Repayments covered more than 12 times.**" |
| 1:55 | **Apply for the growth package** → **Send the application** | "One tap, a banker calls her within two days." The card scrolls back to the chart: the green line turns solid and rises to about €39,000. Point at **Everyone wins**: "For her, +€19,087. For Bank of Cyprus, new lending covered more than 12 times, interest income and deposits that stay. For Jinius, a new merchant." |
| 2:15 | **Ask Pyxis** → microphone, in Greek | Say: **"Πώς μπορώ να αναπτυχθώ;"** Pyxis answers with the same numbers and the apply button. (Or "Μπορώ να αγοράσω φούρνο 6.500 ευρώ τον Ιανουάριο;": "not yet" from cash, but the growth package funds it.) "In Greek, out loud. Every number comes from the same forecast." |
| 2:35 | Business → **Agents** → Activity | "Every action, by Maria, an agent or the assistant, is in the audit log, including her growth application." |
| 2:45 | | "Pyxis turns a cash squeeze into growth the bank funds. **Maria found out in November, not February.** Multiply that by Cyprus's tens of thousands of small businesses." |

If there's time, the Personal side (sidebar **Personal**: "Pyxis found **€1,914 a year** for Maria the person") is a 20-second extra.

Backup lines for the assistant (all give real answers on the demo data, EN and EL): "Who owes me money?" / "Ποιος μου χρωστάει;", "What's my lowest point?", in Personal "How should I invest €200 a month?".
If the microphone fails (noisy room, browser permission), type the question; the answer is the same.
To use a language model instead of the built-in rules engine, set `ASSISTANT_ENGINE=llm`, `LLM_PROVIDER`
(e.g. `anthropic`, `openai`, `gemini`, or a local `ollama`) and its key in `.env`
([providers](assistant-api.md#language-models-assistant_enginellm)); it falls back to the rules engine after
`LLM_TIMEOUT_S` (8 s), so the demo never hangs.

## If there's time, or in Q&A: the rest of the app

Each of these takes 15–20 seconds and answers a question judges tend to ask.

| Question | Show |
| --- | --- |
| "Where do the numbers come from?" | **Cash flow**: every expected payment with its source. Add a what-if ("new oven, €4,500 on 15 January") and the lowest point on Cash flow and Home moves |
| "Can she spend money?" | **Can I afford it?**: type "€6,500 oven in January". The answer is "not yet", with the day it would hurt and why, and options such as a smaller amount, a later date, splitting it or financing |
| "What do the agents actually do?" | **Agents**: what each one watches and is never allowed to do, plus the reminders it wrote, in Greek and English |
| "What does Bank of Cyprus get?" | **Financing**: the offer's repayment schedule, the products compared, and what a lender looks at |
| "Does she have to log in every day?" | **Weekly brief**: the Monday note. **Alerts** bell: what needs her attention now |
| "Is the data safe?" | **Settings**: consent scope and expiry, disconnect, what Pyxis never keeps, download my data |
| "Is this a real business?" | **Reports**: six months of her actual pattern, such as Saturdays bringing in 77% more than Tuesdays, and a profit of about 8% |

## If something breaks

- **Wi-Fi or sandbox down:** the demo runs on demo data (`MOCK_MODE=true`) with no network calls
  to the bank. That's the default.
- **Page stuck:** reload. State lives in the database, so you continue where you were.
- **Want to start over:** `POST /demo/reset`, then reload.
- **Total failure:** play the backup video.

## Live sandbox variant (verified end to end on 27 Nov)

In `.env` (keep `BOC_CLIENT_ID`/`BOC_CLIENT_SECRET` as they are):

```
MOCK_MODE=false
BOC_STORY=overlay
BOC_REDIRECT_URI=http://localhost:3000/callback/boc
```

Then restart the API (`docker compose up -d --build api`). The mode badge then reads "BoC sandbox · demo story"
(`/bank/status` → `"story": "overlay"`).

- **What's real:** every Bank of Cyprus call. The consent is real (subscription, the BoC sandbox
  login, activation), and so are the account (351012345671, "ANDREAS MICHAEL") and the balance
  call. Approving the supplier batch calls the sandbox signer and `POST /v1/massPayments`, and
  then reads the per-payment status back (`PDNG`: waiting for a signatory in 1bank, which the
  API can't approve).
- **What's the story:** the balance figure, the 6-month history, invoices and bills of Maria's
  bakery, layered on the real account. The sandbox account itself holds a flat €50,000 and
  eleven test credits from 2020, so it can't show a cash gap. The forecast stays the pitch's:
  **€4,607 short on 12 February.**
- **Connect on stage:** **Connect Bank of Cyprus** opens the BoC sandbox login. Enter username
  **999999** and passcode **112233** (the portal's public test user, "How to test our APIs",
  section 3). On the Consent page, tick account **351012345671** (ticking more is fine; Pyxis
  shows only the current account), click **Submit**, type any OTP such as 123456, then click
  **Confirm**. It takes about 20 seconds.
- **Reset** works in this mode too, but it also drops the bank connection, so you connect again
  (step above). Reset before you go on stage, not during the pitch.
- `BOC_REDIRECT_URI` must be the redirect URI registered on the BoC app (developer portal → My Apps).
  For the hosted demo, register `https://<DOMAIN>/callback/boc` there first.
- `BOC_STORY=off` shows the sandbox's own data (€50,000, no gap, empty invoices without Jinius
  credentials). It's useful to prove the plumbing, not for the pitch.
- **Fallback:** if the sandbox or Wi-Fi fails, set `MOCK_MODE=true` again and restart the API.
  Every request and response, and the two sandbox gotchas, are in `docs/api-notes.md`.

## Live sandbox stage checklist

Rehearsed end to end on 28 Nov with `web/e2e/live-sandbox.spec.ts` (real BoC sandbox, real Jinius, two
clean runs). Rerun it any time: `cd web && E2E_LIVE=1 pnpm exec playwright test live-sandbox --project=desktop`.
The rehearsal leaves the stack reset, on the landing page.

**Ten minutes before**

1. `.env`: `MOCK_MODE=false`, `BOC_STORY=overlay`, `JINIUS_STORY=overlay`,
   `BOC_REDIRECT_URI=http://localhost:3000/callback/boc`. Start with `docker compose up -d` (no `MOCK_MODE_OVERRIDE`).
2. `curl localhost:8000/bank/status` should show `"mock_mode": false` and `"story": "overlay"`.
3. `curl -X POST localhost:8000/demo/reset`, then open `http://localhost:3000`. You should see the landing page
   with **Connect Bank of Cyprus**. Use `localhost`, not `127.0.0.1`: the BoC redirect is registered for `localhost`.
4. Open the BoC sandbox login once in another tab (`https://sandbox.bankofcyprus.com`) so DNS and TLS are warm,
   then close it.
5. Keep a terminal open with the fallback command (below) typed, ready to run.
6. Have the backup video open in another tab, as for the demo-data run.

**Logging in fast (about 20 s by hand)**: **Connect Bank of Cyprus**, username `999999`, Enter, passcode
`112233`, Enter. Tick **every account** (the current account **351012345671** and the savings account: a goal's
standing order needs savings in the consent), **Submit**, type OTP `123456` (any value works), **Confirm**.
Talk over it: "This is the real Bank of Cyprus sandbox login, and this is the consent screen."

**What each step takes on the sandbox** (rehearsal, app time without the presenter's clicks):

| Step | Time | Note |
| --- | --- | --- |
| Landing → BoC login page | 0.9 s | real subscription created first |
| BoC login + consent + OTP | 1 s scripted, ~20 s by hand | the BoC pages |
| Back to Home "Here's your day" | 2.4–2.8 s | code → token, activate, accounts, balance, statement, agents |
| Cash flow ("short on 12 February") | 0.2 s | |
| **Approve all** → bridge offer | 2.9–3.4 s | real signed `POST /v1/massPayments` and status read-back; the button says "Sending the batch to Bank of Cyprus…" |
| Apply in one tap → gap closed | 0.2 s | |
| Cash or loan? for the oven | 0.4 s | |
| Get pre-approved → "Bank of Cyprus said yes" | 4.6 s | the mocked bank "reviews" for `PARTNER_AUTO_DECISION_S` (4 s) while the card says "Sent to Bank of Cyprus". Set it to 2 in `.env` for a faster beat |
| 12-month line | 0.3 s | |
| Ask Pyxis in Greek ("Μπορώ να αγοράσω φούρνο 3.000 ευρώ τον Ιανουάριο;") | 0.2 s | rules engine; answers "Όχι ακόμα…" in Greek, with Greek cards |
| Activity log | 0.1 s | the batch appears as "Done: Pay 3 supplier bills (€2,155) in one Bank of Cyprus batch" (tap **Show more** to reach it) |

The batch goes to the sandbox as `PDNG` (waiting for a 1bank signatory), with three BoC payment ids. Every approve
button is disabled while it runs, so a second tap can't send the batch twice; a repeat request gets a 409.

**If the sandbox or Wi-Fi fails: 10-second fallback to demo data**

```
MOCK_MODE_OVERRIDE=true docker compose up -d api && curl -X POST localhost:8000/demo/reset
```

(or set `MOCK_MODE=true` in `.env` and run `docker compose up -d api`). Reload the page, click
**Connect Bank of Cyprus** (it now connects at once with no BoC login), and continue the script. The numbers are
the same. To go back to the sandbox, run `docker compose up -d api` without the override, then reset.

## Re-recording the backup video

`docs/demo/pyxis-demo.mp4` (1920×1080, H.264, about 77 s) is recorded and composed by `scripts/demo-video/`:
Playwright drives the web app, an XCUITest (`ios/PyxisUITests/DemoVideoUITests.swift`, skipped unless
`PYXIS_RECORD=1`) drives the iPhone simulator, both from one timeline against one demo API, and ffmpeg puts
them side by side with a caption per step. With a demo API and web running (MOCK_MODE=true, not the stage
stack: it resets the demo), one command re-records it:

```bash
scripts/demo-video/run.sh
```

See `scripts/demo-video/README.md` for the ports, the timeline and how to change a caption.

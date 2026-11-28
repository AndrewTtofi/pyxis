# Pyxis for iOS

A native iPhone (and iPad) app for Pyxis, in `ios/`. It is a **client of the same FastAPI backend** as the web
app: there is no business logic in the app. Every number comes from the API and every write is an explicit tap
(with a confirmation for anything that moves money), as on the web. Licence: CC BY-SA 4.0.

- Swift 6 (strict concurrency, MainActor by default), SwiftUI, Swift Charts, Observation (`@Observable`),
  `async`/`await` `URLSession`, Speech + AVFoundation. **No third-party packages.**
- Deployment target iOS 26; built and tested with Xcode 27.2 on the iOS 27.0 simulator.
- Bundle id `org.pyxis.app` (placeholder), display name "Pyxis".

## Build and run

```bash
docker compose up -d                 # API on http://localhost:8000 (the simulator reaches the Mac's localhost)
cd ios
brew install xcodegen                # once (free); the .xcodeproj is generated, not committed
xcodegen generate
open Pyxis.xcodeproj                 # Run on an iPhone simulator
```

Command line:

```bash
xcodebuild -scheme Pyxis -destination 'platform=iOS Simulator,name=iPhone 18 Pro' build
xcodebuild -scheme Pyxis -destination 'platform=iOS Simulator,name=iPhone 18 Pro' test -only-testing:PyxisTests
```

The demo-path UI test needs the API running and a clean demo:

```bash
curl -X POST http://localhost:8000/demo/reset
TEST_RUNNER_PYXIS_LANG=el TEST_RUNNER_PYXIS_SHOTS_DIR=/tmp/pyxis-shots \
  xcodebuild -scheme Pyxis -destination 'platform=iOS Simulator,name=iPhone 18 Pro' test -only-testing:PyxisUITests
curl -X POST http://localhost:8000/demo/reset   # so the web demo starts clean
```

It connects, approves the whole plan (confirming the dialog), applies for the bridge loan, applies for the growth
package, opens Ask Pyxis and asks "Who owes me money?" ("Ποιος μου χρωστά;" in Greek), taking a screenshot at each
step (also attached to the `.xcresult`). `PYXIS_LANG` is `en` (default) or `el`.

On a physical device, set your own team under Signing (a free Apple ID works for a personal device) and point
Settings → Pyxis server at the Mac on the same Wi-Fi, e.g. `http://<mac-name>.local:8000` (the phone can't reach the
Mac's `localhost`). App Transport Security allows plain HTTP to `localhost` and to local-network hosts
(`NSAllowsLocalNetworking` in `ios/Pyxis/Info.plist`); any other server must use HTTPS. The API's port must listen
beyond `127.0.0.1` for this (the compose file binds it to `127.0.0.1`). `CORS_ORIGINS` does not matter for the app
(it is not a browser).

### Launch arguments and deep links (for demos and screenshots)

| Argument | Effect |
| --- | --- |
| `-PyxisLang en\|el` | Language for this launch (otherwise the saved choice, then the device language) |
| `-PyxisBaseURL <url>` | API base URL for this launch |
| `-PyxisTab business\|personal\|settings` | Start tab |
| `-PyxisRoute ledger\|offers\|city\|jinius\|reports\|cashflow\|agents\|brief\|alerts\|afford\|inventory\|activity\|import\|save\|invest\|deals\|transactions\|spending\|personal-city\|all-transactions\|personal-all-transactions\|funding\|hire\|plans` | Open a screen (`funding` = Cash or loan?, `hire` = Can I hire?, `plans` = guided plans; a goal path needs `-PyxisHref "/personal/goals/path?goal=<id>"`) |
| `-PyxisScrollTo top\|chart\|decision\|moves\|opportunities` | Scroll the business overview to a section (`offer`, `grow`, `plan` → the "next step" slot); `moves` / `opportunities` open their screen under More |
| `-PyxisHref <web route>` | Open a web route after boot, e.g. `/loans?purpose=Deck%20oven&amount=650000`; an anchor opens a tab (`/city#roadworks`, `/jinius#shop`, `/cashflow#grow`, `/cashflow#whatifs` opens "Test a scenario") |
| `-PyxisHomeTab decisions\|moves\|city\|opportunities` | Start Home on that tab (`city` = Nicosia) |
| `-PyxisAsk "<question>"` | Open Ask Pyxis and send the question |
| `-PyxisWebConsent YES` | Use the consent page (browser sheet) even in demo mode, to try the hand-back below |

Deep links: `pyxis://ask?q=Who%20owes%20me%20money%3F`, `pyxis://open?href=/invoices`,
`pyxis://bank/callback?code=…&state=…&subscription_id=…` (the bank login hand-back, below).

### Bank login returns to the app

1. The app calls `POST /bank/connect {"return_to": "pyxis://bank/callback"}`. The API accepts `return_to` only if it
   is on `BOC_APP_RETURN_URLS` (comma-separated, exact match, default `pyxis://bank/callback`; anything else is a
   400) and marks the OAuth `state` as `<token>.<index in the list>` (token_urlsafe never contains a dot).
2. With live credentials the authorize URL is the Bank of Cyprus login. The app opens it in
   `ASWebAuthenticationSession` (SwiftUI `webAuthenticationSession`, callback scheme `pyxis`, ephemeral).
3. The bank redirects to the registered `BOC_REDIRECT_URI` (the web's `/callback/boc`). When the state has the
   dot, the page asks `GET /bank/return?state=…`, which answers only for a fresh (15 min) pending consent with that
   exact state and an index still on the allow-list, and then redirects to
   `pyxis://bank/callback?code=…&state=…&subscription_id=…`. Otherwise (the web flow) the page completes the
   consent itself, unchanged. The page never redirects to an address it read from the URL, so it can't be used
   as an open redirect (`api/tests/test_bank_return.py`).
4. The browser sheet closes on the `pyxis:` URL and the app posts the code to `POST /bank/callback`. The same
   link opened outside the sheet (e.g. from Safari) is handled by `onOpenURL`.

In demo mode the authorize URL already carries the code, so the app skips the sheet (the 3-minute demo has no
system prompt). `-PyxisWebConsent YES` forces the sheet, so the whole round trip through the web page can be
tried locally (the web container must include the callback change).

```bash
xcrun simctl launch booted org.pyxis.app -PyxisLang el -PyxisAsk "Μπορώ να αγοράσω φούρνο 3.000 ευρώ τον Ιανουάριο;"
```

## What's in it

| Area | Screens | API |
| --- | --- | --- |
| Onboarding | "What do you want to manage?" (business / personal / both, default both), Connect Bank of Cyprus, Jinius status, consent note | `GET /bank/status`, `/integrations`, `/profile`; `PUT /profile` (only if the choice changed); `POST /bank/connect` → `POST /bank/callback` |
| Business overview | Opens like the web Home: the date, "Good morning, Maria. Here's your day." (owner's first name from the profile, "Μαρία" in Greek, no name for imported data), then one sentence ("You'll be €4,607 short on 12 February." / "Your cash is fine until …") with status icon + word and "Why is this happening?" behind a disclosure; **Your next step**: one decision card (Pyxis's open steps → **Yes, do them all**, then the bridge offer, then "Now grow", then a running guided plan's step), each with one main button + **Not now** and the rest behind **More details**, as the first of three tabs **Decisions (n) · Next moves (n) · Opportunities (n)** (`Support/Tabs.swift` `PageTabs`; the counts come from `/proposals`, `/actions/next`, `/opportunities`); four big tiles (Cash flow, Invoices & bills, Loans & growth, Inventory); the forecast chart (**The next 3 months / Next 12 months**, win-win under 12 months); **More** (Pyxis suggests, Jinius opportunities, next moves, guided plans, staff, and every other tool, each on its own screen) | `POST /agents/run` (once per visit, like the web), `GET /proposals`, `/forecast`, `/financing/growth/path`; `POST /proposals/{id}/approve\|reject`; `POST /financing/growth/apply` |
| Jinius opportunities (business overview) | Order requests in plain words (who wants what, what you'd keep, whether you have the kitchen time and cash, when you pay and get paid), **Send to Jinius** behind a confirmation that lists what is shared, "Jinius is checking it" (polls), Jinius's answer, **Take the order** (adds its cash flows to the forecast), Not now | `GET /opportunities`, `POST /opportunities/{id}/accept {"consent":true}\|dismiss\|confirm` |
| Invoices & bills | Invoices / bills segmented, overdue and reminder badges | `GET /ledger` |
| Suppliers & offers | Yearly saving, today vs same-quality candidate, reasons, **Request a quote via Jinius** (confirm) / Not now | `GET /offers/savings?workspace=business`, `POST /offers/savings/{id}/switch\|dismiss` |
| Smart Nicosia | Tabs like the web: **Your street** (effect on sales, suggestions as decision cards) · **Events** (events, weekly footfall chart) · **Today** (weather risk, day by day behind a disclosure) · **What you owe** (business / home fees; **Schedule via Bank of Cyprus** or **Pay by card (JCCsmart)** after "Do this now?", then the JCCsmart page opens) · **For the city** (Economic pulse PDF via the share sheet, parking prices that follow the street) · **Roadworks** (the shop's Bank of Cyprus bridge offer; the simulator: pick works, move them a week at a time or "least harmful dates", planned → moved for businesses below their safety cushion, sales at risk, bridge loans, with Better / Worse pills, street by street behind a disclosure, the k = 5 note, **Propose it to Bank of Cyprus** after "Do this now?") | `GET /city/overview\|weather\|fees\|roadworks\|parking-pricing\|pulse.pdf`, `POST /city/fees/{id}/pay`, `POST /city/roadworks/bridge` |
| Through Jinius | Under More (and `/jinius` links): **New customers** (the opportunities, first) · **Invoices** (sent / paid / not due / late, public-sector invoices with the 20-day promise) · **Suppliers** (an invitation card per supplier not on Jinius, sent after "Do this now?", Not now; tenders and supplier counts behind a disclosure) · **Your shop** (Marketplace orders, the shop draft created after "Do this now?", preview). Every part carries "Jinius (mock until the API is shared)" | `GET /jinius/activity\|suppliers\|shop`, `POST /jinius/suppliers/{id}/invite\|dismiss`, `POST /jinius/shop` |
| Reports | **Download PDF** (share sheet), key figures, money in/out chart, top customers and suppliers | `GET /reports`, `GET /reports/pdf?lang=` |
| Personal | Date, greeting ("Good morning, Maria. Here's your money coach's briefing.") and the month in one sentence with the open savings suggestions, net worth, accounts, this month, categories, insights, coming up; Save (safety net, suggestions approve / dismiss, goals + new goal, subscriptions); Invest (profile, mix donut, projection chart, products, holdings); Better deals | `GET /personal/overview\|savings\|invest`, `POST /personal/suggestions/{id}/approve\|dismiss`, `POST /personal/goals`, `PUT /personal/invest/profile`, `POST /personal/invest/orders`, `GET /offers/savings?workspace=personal` |
| Jinius Marketplace (personal Better deals) | Category chips, offers from merchants on Jinius ("Sold by … on Jinius Marketplace (mock)"), **Buy for €X** in cash (confirm; moves the current account) or **Spread the cost with Bank of Cyprus** (quote sheet with options and what is shared → pre-approval → **Pay with this loan**) | `GET /marketplace/search`, `POST /marketplace/orders`, `POST /loans/quote`, `POST /loans/applications`, `GET /loans/applications/{id}`, `POST /loans/applications/{id}/accept` |
| Ask Pyxis | A sheet available from every tab (the bar above the tab bar): starter prompts, metric / forecast / list / afford cards, action buttons with inline confirm (call the action's `method` + `path` + `body`, then refresh every screen), navigation actions mapped to native screens, follow-up chips, **voice input** (Speech, `el-GR` / `en-GB`) and **spoken replies** (AVSpeechSynthesizer, toggle) | `GET /assistant/suggestions`, `POST /assistant/chat` |
| Cash flow | Headline, cash today / in / out / lowest / closing, then tabs **Plan** (bridge offer, Pyxis's steps with Approve all, the plan's rows) · **Grow** (the growth plan: headline, the three steps with "Include in the plan", the loan in plain words with rate and interest behind More details, **Apply for the growth plan** after "Do this now?") · **Expected payments** (what-ifs inside **Test a scenario** (add a one-off, a customer paying on a date, or a bill on another day; remove), Pyxis's plan rows, every expected payment (in / out filter, **10 per page**), week by week behind a disclosure (5 per page)) · **Activity** (the audit log, 10 per page) | `GET /cashflow`, `POST /cashflow/what-ifs`, `DELETE /cashflow/what-ifs/{id}`, `GET /financing/growth\|growth/application`, `POST /financing/growth/apply`, `GET /audit` |
| Agents | Headline stats, **Run agents now**, the five agents (role, counts, what each watches / may suggest / will never do), everything they suggested with an agent filter, reminders to customers (both **show 5, then Show more**) | `GET /agents/summary\|history\|messages`, `POST /agents/run` |
| Weekly brief | Week picker, the note as an email (subject, intro, sections, sign-off), **Share** (the plain-text email from the API) | `GET /brief?week=&lang=`, `GET /brief/email.txt` |
| Alerts | Bell on the overview with an unread badge (seen ids kept on the device) → list with severity, kind, "New", and a link to the screen that deals with it | `GET /alerts` |
| Can I afford it? | What / amount / once or monthly / date → verdict, headline, reasons, lowest balance before and after, chart, other ways to make it fit ("Check this instead") | `POST /afford/check` |
| Smart loans | From "Can I afford it?" (**See loan options**) or the assistant ("Can I get a loan for a €2,500 laptop?" → **Get pre-approved**, `/loans` and `/personal/loans` hrefs). **One step per screen** with "Step 2 of 5" and Back / Next: 1 can you pay cash (free fixes behind a disclosure), 2 choose a Bank of Cyprus option (APR and interest under **More details**), 3 your grade in one sentence + **Why this grade**, 4 what is shared (consent), 5 the bank's answer (polled), **Accept** with "Do this now?", pack PDF. Routes `loans`, `personal-loans`. UI test `LoansUITests` (`PYXIS_API_URL`, `PYXIS_LANG`) | `POST /loans/quote`, `POST /loans/applications`, `GET /loans/applications[/{id}]`, `POST /loans/applications/{id}/accept` |
| Upload statement | Business or personal side, how to export from 1bank, **Choose a file** (CSV / OFX document picker) or the bundled sample, preview (summary, warnings, first rows with Show more, account name / type / balance), **Import**, imported-data status with delete. Only Bank of Cyprus 1bank exports can be imported (Import stays disabled otherwise). As on the web, what you manage follows the imports (one side imported → that side only; deleting it → "both") | `POST /import/preview\|commit` (multipart), `GET /import/status`, `DELETE /import?workspace=` |
| Activity | The audit log, newest first, 15 per page (from Settings) | `GET /audit?limit=500` |
| Transactions (personal) | Category filter, 10 per page (also the **All payments** tab of Spending) | `GET /personal/transactions?limit=500` |
| Path to a goal | **See your step-by-step path** under every savings goal (Save) and home / car goal (Goals). Your path to X: progress, "1 of 3 steps done", the sentence, **Without these steps / With these steps** dates ("3 months sooner"), the fits badge (It fits / Tight / Doesn't fit yet) and why; the steps as cards that open (the next one open by itself) with step number, status word, who helps (Bank of Cyprus / Pyxis / Jinius), how, "Who helps", the cuts (3, then Show more), one main button: post actions after **Do this now?** (the cuts listed), links to native screens (loans), the Jinius step shows its marketplace listing with the usual buy flow. Route `goal-path` (`-PyxisHref "/personal/goals/path?goal=1"`) | `GET /personal/goals/{id}/path`, the step's `POST` (`/personal/goals/{id}/standing-order`, `/personal/goals/{id}/path/free-up`) |
| Picked for you (personal Better deals, first tab) | Interest chips (All, Fitness, Coffee…), the unused-gym note, two picks then Show more, each with the why line and the reason and the marketplace buy flow (cash after a confirmation, BoC instalments, smart loan); a pick just ordered stays on screen as ordered; the sample-listings note. **Ways to save** is the second tab (the earlier Better deals). Personal Home: **On Jinius** tab with the teaser (why once, the first two picks, See all your picks) | `GET /personal/picks`, `POST /marketplace/orders`, `/marketplace/checkout` |
| Spending (personal, new) | Tabs **Where it went** (this month's categories with budget, vs last month and a **Pyxis: …** hint per category; tap → All payments filtered) and **Pyxis suggests for your spending** (one tip card at a time: partner, figure, why, link tips open the screen, do tips ask **Do this now?**, Not now) · **All payments** (See all transactions + the payments list). Route `spending`, tile on the personal Home | `GET /personal/overview`, `GET /personal/tips`, `POST /personal/tips/{id}/approve\|dismiss` |
| Smart Nicosia everywhere (business) | Home tab **Nicosia** (the city line + See the city, then the stock / staff / delivery tips, 2 then Show more, Why: Smart Nicosia); forecast chart: a faint band over each city event (verdigris busier, carob quieter; VoiceOver reads the event and its effect), "Nicosia events" in the legend and the note under the chart naming the next two events; Inventory: **Get ready for the city's busy days** behind a disclosure; Staff: **Extra hands for city events** | `GET /city/prep?lang=`, `/forecast` `signals` |
| Your city (resident) | Headline, then tabs **For you** (decision cards: schedule the household refuse fee with Bank of Cyprus, park at Tripoli Bastion, your drive, this weekend, bus 2 days a week, a local shop on Jinius) · **This weekend** (the Municipality's events, free / about €X, nicosia.org.cy link) · **Your drive** (Waze closures, planned works, parking vs the car park) · **Local shops** (order after **Do this now?**, "Ordered · ref …") · **What you owe** (the household's fees); where the data comes from behind a disclosure. Personal Home: **Your city** tab (headline + top two cards) and tile. Route `personal-city`; `/city` opens it for a personal-only user | `GET /city/resident?lang=`, `POST /city/fees/{id}/pay`, `POST /city/resident/local/{shop_id}/order`, `GET /city/fees?payer=household` |
| All transactions (business and personal) | From Cash flow → Activity and Spending → All payments (**See all transactions**), routes `all-transactions` / `personal-all-transactions` (web `/transactions`, `/personal/transactions`): type chips with counts (Everything first, horizontal scroll), search (waits for a pause), sort menu (newest / oldest / largest / smallest / name / category), **More filters** sheet (category, account, from / to, in or out, only the ones I changed; "More filters (2 on)"), totals for what you see (in, out, difference, count), 10 rows per page with previous / next and "1–10 of 340", a tap on a row opens the category sheet (new category, **Always for <name>**, the note that the forecast keeps Pyxis's sorting, Save, **Back to Pyxis's choice (…)**), a notice with **Undo**, "Changed by you" / "Always for <name>" on the row, **Download as a spreadsheet** (CSV to the share sheet) | `GET /transactions`, `PUT\|DELETE /transactions/{id}/category`, `GET /transactions/export.csv` |
| Not connected | Any screen whose endpoint answers 409 "No active bank connection" shows "You're not connected to Bank of Cyprus" with **Connect Bank of Cyprus** (the same connect flow; the screen reloads in place), and the app re-checks `/bank/status`, so it falls back to the connect screen when the connection is really gone (navigation is kept, so connecting returns to the same screen). The connect copy asks to tick all accounts on the bank's page (goals save into the savings account) | `GET /bank/status`, `POST /bank/connect` |
| Settings | **Cash safety buffer** (whole euros, full-replace `PUT /profile`), links to Upload statement and Activity, language EN / EL, what you manage (full-replace `PUT /profile` preserving every other field), API base URL (default `http://localhost:8000`), disconnect bank, **Reset demo**, about + CC BY-SA 4.0 | `PUT /profile`, `DELETE /bank/connection`, `POST /demo/reset` |

Tabs follow the account type: Business and Personal for "both", only one of them otherwise.

### Design

- Palette from `web/app/globals.css`: ink `#0b2a30` navigation bar and launch screen, limestone `#f2f4f3`
  background, white cards with the web's 14 pt radius, verdigris-deep `#1b6a60` actions, shortfall `#c93a3a`,
  copper Ingot mark. The app runs in light mode (like the web).
- Mark (D1, "Ingot + needle"): the copper ingot with β, α, γ Pyxidis cut out as three four-point stars in a
  rising line (`docs/brand/logo-d-constellation.svg`). `IngotMark` cuts the stars out with a `destinationOut`
  blend and draws the plain ingot under 28 pt, where the stars would be specks.
- App icon: `docs/brand/icon-d.svg` (copper-light ingot with the stars, on ink), rendered to `AppIcon-1024.png` by
  `ios/scripts/make_icon.swift` (`swift ios/scripts/make_icon.swift <out.png>`).
- Accessibility: Dynamic Type everywhere (system text styles), 44 pt minimum targets, VoiceOver labels and values
  on every chart mark (date + amount) and on each chart, combined elements for stats and rows, contrast from the
  web's audited palette.

### Language

All UI strings live in `ios/Pyxis/Resources/Localizable.xcstrings` (String Catalog, English + Greek, keys mirror
the web's message keys, e.g. `forecast.short`, `growth.card.title`). The app switches language in place: it
reads the chosen language's compiled `.lproj` bundle (`Support/Strings.swift`), so no restart is needed. API text
uses the `_el` twin fields, and `lang=` is sent where the API takes it. Money is formatted with `en-CY` / `el-CY`
(`€4,607` / `4.607 €`), dates as "12 February" / "12 Φεβρουαρίου"; chart axes use the same formatters.

### Networking

`Networking/APIClient.swift`: snake_case JSON, short retries when the API is restarting (connection refused,
502/503). App Transport Security allows plain HTTP only to `localhost` and local-network hosts such as `<mac>.local`
(`NSAllowsLocalNetworking`); no arbitrary loads. Any other server must use HTTPS.

## Layout

```
ios/
  project.yml                    xcodegen spec (targets Pyxis, PyxisTests, PyxisUITests)
  Pyxis/App/                     PyxisApp, AppModel (state, navigation, connect flow, launch args)
  Pyxis/Networking/              APIClient, Models (+ assistant, B2C, city, funding, Jinius hub, loans,
                                 personal extras, screens, transactions), JSONValue
  Pyxis/Support/                 Theme, Format (money/dates), Strings, Loader, Decision cards, Paging, Tabs
  Pyxis/Features/Onboarding/     ConnectView
  Pyxis/Features/Business/       Overview, Cash flow, Plan, Grow, Charts, Agents, Afford, Alerts, Brief, Ledger,
                                 Offers, Jinius, Opportunities, City, Funding, Guided plans, Inventory, Staff, More
  Pyxis/Features/Personal/       Overview, Spending, Save, Big goals, Goal path, Invest, Picks, Marketplace,
                                 Transactions, Your city
  Pyxis/Features/Loans/          LoansView (smart loans, one step per screen)
  Pyxis/Features/Import/         ImportView (statement upload)
  Pyxis/Features/Shared/         All transactions, next moves, "Pyxis found you" card, B2C views
  Pyxis/Features/Assistant/      AssistantView, AssistantModel, SpeechController
  Pyxis/Features/Settings/       SettingsView, ActivityView
  Pyxis/Resources/               Assets (AppIcon, colours), Localizable.xcstrings
  PyxisTests/                    48 unit tests: money/date/catalog, decoding over Fixtures/*.json, parity, transactions
  PyxisUITests/                  27 UI tests: the demo path, screens, parity, funding, loans, inventory,
                                 opportunities, next moves, personal (most need PYXIS_API_URL); DemoVideoUITests
                                 records the demo video (skipped unless PYXIS_RECORD=1)
  scripts/make_icon.swift        Renders the app icon
```

`PyxisTests/Fixtures/*.json` were captured from the local API in mock mode (demo data only: Maria's Bakery,
fictional suppliers, `.example` e-mail addresses).

## API gaps (worked around in the app)

1. ~~Live Bank of Cyprus consent can't return to the app.~~ Fixed: see "Bank login returns to the app" above.
   Not yet tried against the live sandbox (needs credentials); a universal link would avoid the custom scheme.
2. **Assistant, alert and city links are web routes.** `actions[].href`, `/alerts` `href` and `/city/overview`
   `suggestions[].href` are paths like `/invoices`, `/financing#grow`, `/cashflow`. `AppModel.navigate(href:)` maps
   each to a native screen (`/cashflow`, `/agents`, `/afford`, `/brief`, `/city`, `/jinius`, `/offers`, `/import`,
   `/invoices`, `/reports`, `/audit`, `/personal/*`), and an anchor or `?tab=` to the screen's tab (`/cashflow#grow`,
   `/city#owe`, `/jinius#suppliers`, `/#moves`; `AppModel.tabRequest`); `/financing` opens the overview at the bridge offer (`#grow`: at "Now
   grow"), since the app has no separate financing page. A stable route id next to `href` would avoid the mapping.
3. **`PUT /profile` is a full replace.** `docs/offers-api.md` says omitting `account_type` resets it to `both`; the
   OpenAPI marks it nullable. The app always sends back the whole profile it read (every field, including
   `account_type`), so either behaviour is safe.
4. **One shared demo state.** The API is single-tenant: the web app, the iOS app, test suites and other agents see
   and change the same proposals and connection. A reset or reconnect from another client shows up in the app on
   the next refresh (pull to refresh, or any action). Not a bug, but worth knowing during a live demo: run one
   client at a time, and `POST /demo/reset` before starting.
5. **No per-call engine for starters.** `GET /assistant/suggestions` doesn't say which engine is active; the app
   shows "Answers from your data, no AI service" until a reply says `engine: "llm"` (then "Answers by AI
   (<provider_label>)").

### Simple by default (owners who are not used to apps)

- Plain words from `docs/plain-words.md` (shared with the web): "Pyxis suggests", "Yes, do it", "Not now",
  "Test a scenario", "safety cushion", "Least cash you'll have", "Leaves you €N more when money is tightest";
  APR and total interest only behind **More details**. Pyxis is feminine in Greek (η Pyxis).
- One decision per card (`Support/Decision.swift`: `DecisionCard`, `confirmDecision`, `StatusPill`,
  `DetailsDisclosure`, `ButtonPair`), used by the overview, Pyxis's steps, next moves, Jinius opportunities,
  inventory needs, funding and guided plans. Every action asks **Do this now?** → **Yes, do it** / **Go back**.
- Status is always SF Symbol + colour + word (`StatusPill`); VoiceOver reads "Status: …".
- Dynamic Type everywhere: no fixed font sizes, button pairs and label/value rows stack at accessibility sizes,
  tiles go to one column, the grade badge scales (`@ScaledMetric`). `DemoPathUITests.testDemoPathAtLargestText`
  runs the demo at the largest accessibility size and checks every key button is hittable and ≥ 44 pt.
- Increase Contrast: secondary text, hairlines and verdigris switch to darker shades (`Color(hex:highContrast:)`).

### No long scrolling pages

Card lists show 5 and then **Show N more** / **Show fewer** (`ShowMoreList`: offers, invoices and bills, agent
history and reminders, alerts, brief sections, savings suggestions and goals, investment products, city events);
tables page 10 rows at a time with previous / next and "1–10 of 78" (`PagedList`: cash-flow payments and weeks,
activity, personal transactions, coming up). Both in `Support/Paging.swift`, strings from the web's `list.*`.

### Tests

48 unit tests in `PyxisTests` and 27 UI tests in `PyxisUITests` (counted 28 Nov, `grep "func test"`).

- `PyxisTests`: formatting, the string catalog, decoding of every fixture (incl. cash flow, agents, brief, alerts,
  audit, afford, import preview / status, transactions), euro parsing, and the assistant's web routes → screens.
- `PyxisUITests/DemoPathUITests`: the 3-minute demo.
- `PyxisUITests/OpportunitiesUITests`: send a Jinius opportunity with consent, Jinius approves it through the
  partner API, take the order (forecast moves); and a personal cash purchase from a merchant on Jinius (balance
  moves, Jinius sees the order). Needs `PYXIS_API_URL` (resets that API's demo).
- `PyxisUITests/ParityUITests`: the Home tabs, Through Jinius (invoices, invite a supplier, create the shop draft)
  and the roadworks simulator (best dates lower the count, k note, propose the street bridge). Needs `PYXIS_API_URL`
  (resets that API's demo); `PYXIS_LANG=en|el`.
- `PyxisTests/ParityTests`: decoding of the Jinius, city and growth-plan fixtures, anchors → tabs, greeting, strings.
- `PyxisTests/PersonalExtrasTests`: goal paths (simple and home; action bodies keep their snake_case keys), picks
  (and keeping an ordered pick on screen), tips and hints, city prep and the chart bands (clamped to the chart),
  the resident's city, the new routes, the "not connected" detection, strings. `PyxisTests/TransactionsTests`: the
  All transactions list (business / personal), summary, PUT answer, Undo and the query the filters build.
- `PyxisUITests/PersonalExtrasUITests`: Save → path → save with BoC → free up money (API shows 2 of 3 done); the
  home goal's Jinius step; picks (filter, buy, stays as ordered), Spending tips (Not now twice, approve one),
  personal Home tabs; Your city (tabs, order from a local shop, the household's fees); the business Nicosia tab,
  chart note, inventory and staff tips; All transactions (filter, More filters, change to "Always for", Undo
  removes the rule; the personal one from Spending). **Skipped unless `PYXIS_API_URL` is set** (it resets that
  API's demo). `PYXIS_LANG=en|el`, screenshots to `PYXIS_SHOTS_DIR`.
- `PyxisUITests/ScreensUITests`: cash flow (page 2 of the payments, add and remove a what-if), statement import
  (sample → preview → import on the personal side → delete), and a screenshot tour of agents, brief, alerts,
  afford, activity, transactions and settings. Run it after `POST /demo/reset` and reset again afterwards.

## Not in the app (yet)

The full Financing page with lever sliders (the overview has the bridge offer and "Now grow"), "Add to my cash
flow" from Can I afford it?, column remapping for non-1bank CSVs, brief delivery settings, and the business
profile form (Settings has language, account type and the cash buffer).

## Cash or loan? and guided plans

- `FundingView` (route `funding`, web `/funding`): Pyxis's advice for the oven in plain words, one main button
  ("Yes, make me a plan" → `POST /funding/accept`), the two options side by side (stacked when narrow) and the
  details (Swift Charts line per option, the numbers as a list, what the kept cash can do) behind a disclosure.
  The "Can I hire?" segment (route `hire`) is the hiring planner (`GET /funding/hire`).
- `GuidedPlanView` renders any guided plan (`docs/guided-plans.md`); `PlansView` (route `plans`) lists them; the
  business overview shows the running plan's next step first (`GuidedNextStepRow`); Inventory shows Pyxis's
  one-line cash-or-loan suggestion (`FundingNudgeRow`).
- UI test: `PyxisUITests/FundingUITests.swift` (advice headline equals the API's, accept → plan → pre-approval
  screen; hiring planner), in English or Greek with `PYXIS_LANG`.

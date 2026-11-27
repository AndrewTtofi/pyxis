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

On a physical device, set your own team under Signing and point Settings → Pyxis server at a reachable HTTPS URL.

### Launch arguments and deep links (for demos and screenshots)

| Argument | Effect |
| --- | --- |
| `-PyxisLang en\|el` | Language for this launch (otherwise the saved choice, then the device language) |
| `-PyxisBaseURL <url>` | API base URL for this launch |
| `-PyxisTab business\|personal\|settings` | Start tab |
| `-PyxisRoute ledger\|offers\|city\|reports\|save\|invest\|deals` | Open a screen |
| `-PyxisScrollTo top\|chart\|offer\|grow\|plan` | Scroll the business overview to a section |
| `-PyxisAsk "<question>"` | Open Ask Pyxis and send the question |

Deep links: `pyxis://ask?q=Who%20owes%20me%20money%3F`, `pyxis://open?href=/invoices`.

```bash
xcrun simctl launch booted org.pyxis.app -PyxisLang el -PyxisAsk "Μπορώ να αγοράσω φούρνο 3.000 ευρώ τον Ιανουάριο;"
```

## What's in it

| Area | Screens | API |
| --- | --- | --- |
| Onboarding | "What do you want to manage?" (business / personal / both, default both), Connect Bank of Cyprus, Jinius status, consent note | `GET /bank/status`, `/integrations`, `/profile`; `PUT /profile` (only if the choice changed); `POST /bank/connect` → `POST /bank/callback` |
| Business overview | Headline "You'll be €8,897 short on 12 February." with the growth-not-decline line, key stats, forecast chart with **Next 90 days / Next 12 months**, the bridge offer "Apply in one tap", "Now grow" growth package with inline confirm, win-win (you / Bank of Cyprus / Jinius), Pyxis's plan with Approve / Dismiss / **Approve all** and the done list | `POST /agents/run` (once per visit, like the web), `GET /proposals`, `/forecast`, `/financing/growth/path`; `POST /proposals/{id}/approve\|reject`; `POST /financing/growth/apply` |
| Invoices & bills | Invoices / bills segmented, overdue and reminder badges | `GET /ledger` |
| Suppliers & offers | Yearly saving, today vs same-quality candidate, reasons, **Request a quote via Jinius** (confirm) / Not now | `GET /offers/savings?workspace=business`, `POST /offers/savings/{id}/switch\|dismiss` |
| Smart Nicosia | Effect of city events on sales, weekly footfall chart, events, suggestions | `GET /city/overview?lang=` |
| Reports | **Download PDF** (share sheet), key figures, money in/out chart, top customers and suppliers | `GET /reports`, `GET /reports/pdf?lang=` |
| Personal | Greeting, net worth, accounts, this month, categories, insights, coming up; Save (safety net, suggestions approve / dismiss, goals + new goal, subscriptions); Invest (profile, mix donut, projection chart, products, holdings); Better deals | `GET /personal/overview\|savings\|invest`, `POST /personal/suggestions/{id}/approve\|dismiss`, `POST /personal/goals`, `PUT /personal/invest/profile`, `POST /personal/invest/orders`, `GET /offers/savings?workspace=personal` |
| Ask Pyxis | A sheet available from every tab (the bar above the tab bar): starter prompts, metric / forecast / list / afford cards, action buttons with inline confirm (call the action's `method` + `path` + `body`, then refresh every screen), navigation actions mapped to native screens, follow-up chips, **voice input** (Speech, `el-GR` / `en-GB`) and **spoken replies** (AVSpeechSynthesizer, toggle) | `GET /assistant/suggestions`, `POST /assistant/chat` |
| Settings | Language EN / EL, what you manage (full-replace `PUT /profile` preserving every other field), API base URL (default `http://localhost:8000`), disconnect bank, **Reset demo**, about + CC BY-SA 4.0 | `PUT /profile`, `DELETE /bank/connection`, `POST /demo/reset` |

Tabs follow the account type: Business and Personal for "both", only one of them otherwise.

### Design

- Palette from `web/app/globals.css`: ink `#0b2a30` navigation bar and launch screen, limestone `#f2f4f3`
  background, white cards with the web's 14 pt radius, verdigris-deep `#1b6a60` actions, shortfall `#c93a3a`,
  copper Ingot mark. The app runs in light mode (like the web).
- App icon: the Ingot path from `web/components/brand/logo.tsx` in copper-light on ink, rendered to
  `AppIcon-1024.png` by `ios/scripts/make_icon.swift` (`swift ios/scripts/make_icon.swift <out.png>`).
- Accessibility: Dynamic Type everywhere (system text styles), 44 pt minimum targets, VoiceOver labels and values
  on every chart mark (date + amount) and on each chart, combined elements for stats and rows, contrast from the
  web's audited palette.

### Language

All UI strings live in `ios/Pyxis/Resources/Localizable.xcstrings` (String Catalog, English + Greek, keys mirror
the web's message keys, e.g. `forecast.short`, `growth.card.title`). The app switches language in place: it
reads the chosen language's compiled `.lproj` bundle (`Support/Strings.swift`), so no restart is needed. API text
uses the `_el` twin fields, and `lang=` is sent where the API takes it. Money is formatted with `en-CY` / `el-CY`
(`€8,897` / `8.897 €`), dates as "12 February" / "12 Φεβρουαρίου"; chart axes use the same formatters.

### Networking

`Networking/APIClient.swift`: snake_case JSON, short retries when the API is restarting (connection refused,
502/503). App Transport Security allows plain HTTP **only to `localhost`** (`NSExceptionDomains`); no arbitrary
loads. Any other server must use HTTPS.

## Layout

```
ios/
  project.yml                    xcodegen spec (targets Pyxis, PyxisTests, PyxisUITests)
  Pyxis/App/                     PyxisApp, AppModel (state, navigation, connect flow, launch args)
  Pyxis/Networking/              APIClient, Models, AssistantModels, JSONValue
  Pyxis/Support/                 Theme (palette, Ingot), Format (money/dates), Strings, Loader
  Pyxis/Features/Onboarding/     ConnectView
  Pyxis/Features/Business/       Overview, Charts, Plan, offer cards, Ledger, Offers, City, Reports
  Pyxis/Features/Personal/       Overview, Save, Invest
  Pyxis/Features/Assistant/      AssistantView, AssistantModel, SpeechController
  Pyxis/Features/Settings/       SettingsView
  Pyxis/Resources/               Assets (AppIcon, colours), Localizable.xcstrings
  PyxisTests/                    Money/date/catalog tests, decoding tests over Fixtures/*.json
  PyxisUITests/                  DemoPathUITests (the 3-minute demo)
  scripts/make_icon.swift        Renders the app icon
```

`PyxisTests/Fixtures/*.json` were captured from the local API in mock mode (demo data only: Maria's Bakery,
fictional suppliers, `.example` e-mail addresses).

## API gaps (worked around in the app)

1. **Live Bank of Cyprus consent can't return to the app.** `POST /bank/connect` takes no redirect URI, and the
   sandbox redirect goes to the web's `/callback/boc`. In demo mode the authorize URL already carries `code` and
   `subscription_id`, so the app posts them to `/bank/callback` itself (exactly what the web callback page does).
   With live credentials the app shows "connect in the web app for now". Suggested fix: let `/bank/connect` accept
   an allow-listed `redirect_uri` (e.g. `pyxis://callback/boc`, or a universal link) and the app completes the flow
   with `ASWebAuthenticationSession`.
2. **Assistant and city links are web routes.** `actions[].href` and `/city/overview` `suggestions[].href` are paths
   like `/invoices`, `/financing#grow`, `/cashflow`. The app maps them to native screens; routes without a native
   screen yet (`/cashflow`, `/financing`, `/afford`, `/agents`, `/brief`) open the business overview, which shows
   the forecast, bridge offer and growth package. A stable route id next to `href` would avoid the mapping.
3. **`PUT /profile` is a full replace.** `docs/offers-api.md` says omitting `account_type` resets it to `both`; the
   OpenAPI marks it nullable. The app always sends back the whole profile it read (every field, including
   `account_type`), so either behaviour is safe.
4. **One shared demo state.** The API is single-tenant: the web app, the iOS app, test suites and other agents see
   and change the same proposals and connection. A reset or reconnect from another client shows up in the app on
   the next refresh (pull to refresh, or any action). Not a bug, but worth knowing during a live demo: run one
   client at a time, and `POST /demo/reset` before starting.
5. **No per-call engine for starters.** `GET /assistant/suggestions` doesn't say which engine is active; the app
   shows "Answers from your data, no AI service" until a reply says `engine: "claude"`.

## Not in the app (yet)

Cash-flow what-ifs, Can I afford it? as its own screen (ask Pyxis instead), the full Financing page with lever
sliders, Agents history, Weekly brief, alerts and the cash buffer setting, statement upload, the audit log screen.
The demo path doesn't need them; each is one more screen over an existing endpoint.

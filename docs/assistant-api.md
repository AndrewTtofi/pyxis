# Assistant API (`/assistant`)

A conversational CFO the user types or speaks to, in English or Greek, from any page. It answers from the
user's live data (business forecast, invoices, bills, proposals, personal accounts, savings, investing) and
prepares actions. **It never executes anything by itself**: an action comes back as a button; pressing it
calls the existing approve endpoint, which writes the audit log as today.

Two engines behind one interface:
- `rules` (default, free, offline): bilingual intent matching (keywords, amounts like "3.000 ευρώ" /
  "€3k", months/dates in EN and EL) → tool calls → templated answers in the user's language.
- `claude` (only when `ANTHROPIC_API_KEY` is set and `ASSISTANT_ENGINE=claude`): Claude with tool use over the
  same tools. Falls back to `rules` on any error or timeout (8 s).

## `POST /assistant/chat`

Request:
```jsonc
{
  "messages": [ { "role": "user" | "assistant", "content": "string (≤ 2000 chars)" } ],   // last ≤ 20
  "workspace": "business" | "personal",
  "lang": "en" | "el",
  "page": "/cashflow"          // optional, the page the user is on
}
```

Response:
```jsonc
{
  "reply": "Markdown-free plain text, 1–4 short sentences, in `lang`",
  "engine": "rules" | "claude",
  "cards": [
    // zero or more, rendered under the reply
    { "type": "metric", "label": "Lowest point", "value_cents": -889700, "date": "2026-02-12", "tone": "bad" | "good" | "warn" | null },
    { "type": "forecast", "points": [ { "date": "2026-11-27", "balance_cents": 1100000, "with_change_cents": 1100000 } ] },  // ≤ 100 points
    { "type": "list", "title": "Overdue invoices", "items": [ { "label": "Kafeneio Ledra", "detail": "38 days late", "amount_cents": 182000 } ] },
    { "type": "afford", "verdict": "yes" | "tight" | "no", "label": "Oven", "amount_cents": 300000, "lowest_cents": 0, "alternatives": [ { "kind": "split", "label": "3 × €1,000 from January", "verdict": "yes" } ] }
  ],
  "actions": [
    // buttons; the client calls `method path body` then shows `done_label`
    { "id": "a1", "label": "Approve: chase Kafeneio Ledra", "method": "POST", "path": "/proposals/12/approve", "body": null,
      "done_label": "Approved", "confirm": true },
    { "id": "a2", "label": "Open cash flow", "href": "/cashflow" }   // navigation-only action
  ],
  "suggestions": [ "What's my lowest point?", "Who owes me money?" ]   // follow-up chips, in `lang`
}
```

## Intents the rules engine must cover (EN + EL phrasing for each)

Business: overview / "how am I doing", lowest point and when, cash today, who owes me (overdue invoices),
bills due soon, VAT due, what the agents suggest (list open proposals with approve actions), approve all,
run the agents, can I afford X (amount, optional month, optional instalments → `/afford`), what-if (a sale
lost, a big order) via `/cashflow/what-ifs` preview, financing offer, weekly brief summary.

Personal: balances / net worth, spending this month and top categories, how much on eating out (any
category), subscriptions, savings suggestions (with approve actions → `/personal/suggestions/{id}/approve`),
safety net status, goals progress, how to invest X / what fits me (profile, investable, expected return),
"save €X for Y by Z" (creates a goal action → `POST /personal/goals`).

Both: greeting, help ("what can you do"), switch workspace (navigate action), unknown → honest "I can't do
that yet" + 3 suggestions.

Every answer quotes real numbers from the data. Money is integer cents; format in the reply with the
locale (`€4,607` / `4.607 €`).

### Funding advisor and guided plans (`app/assistant/funding_answers.py`)

| Intent | EN | EL | Answer |
| --- | --- | --- | --- |
| funding | "Should I pay cash for the oven?", "Cash or loan for a €2,500 laptop?" | «Να πληρώσω τον φούρνο μετρητά;», «Μετρητά ή δάνειο;» | Pyxis's recommendation (`GET /funding/compare`), lowest point each way, a 12-month card with both lines, what the kept cash can do; buttons "Yes, make me a plan" (`POST /funding/accept`), "Get pre-approved", or "Pay from cash" |
| hire | "Can I hire someone?", "Should I hire a second baker?" | «Μπορώ να προσλάβω κάποιον;» | The hiring planner (`GET /funding/hire`): cost with Cyprus employer contributions, what the hire brings, payback, combined with the oven advice |
| grow_cash | "How do I grow without running out of cash?" | «Πώς να μεγαλώσω χωρίς να μείνω από μετρητά;» | The oven comparison, framed as growth with the bank's money |
| plan_next | "What's next?", "next step" | «Ποιο είναι το επόμενο βήμα;» | The running guided plan's next step and its button, plus "Mark step N done" (`POST /plans/{id}/steps/{step}/complete`); without a plan, the next best moves |

The Claude engine has the same three tools (`funding_compare`, `hire_plan`, `guided_plan_next`); the system prompt
asks it to give Pyxis's own advice in the first person with the tools' numbers only, free fixes first, and to
recommend paying cash when the kept cash has no better use than the loan's cost.

## `GET /assistant/suggestions?workspace=&lang=`

`{ "suggestions": [ "…", "…", "…", "…" ] }` — starter prompts for the empty chat, based on current state
(e.g. a shortfall exists → "How do I close the February gap?").

## Audit

Each chat turn writes one `audit_log` entry (`actor` = `assistant`, `action` = `assistant.answer`, summary =
the intent, never the full user text beyond 200 chars). Actions themselves are audited by their endpoints.

## Implementation notes (backend, `api/app/assistant/`)

- Files: `intents.py` (bilingual NLU: accent/case folding, amounts like `€3,000` / `3.000 ευρώ` / `3k` /
  `τρεις χιλιάδες`, months `January` / `Ιανουάριο` / `Ιαν` / `Γενάρη`, instalments `in 3 payments` /
  `σε 3 δόσεις`, personal categories in both languages), `tools.py` (read-only tools returning data + cards +
  actions; they call the routers' own functions so answers match the pages), `rules_engine.py`,
  `claude_engine.py`, router `app/routers/assistant.py`. Tests: `api/tests/test_assistant.py`.
- Dates resolve against `Settings.today()` (`DEMO_TODAY` = 2026-11-27 in mock mode). "In January" means the
  1st (or today, for the current month); "by June" means 1 June of the next June.
- Short follow-ups inherit the previous question: "Can I afford a €3,000 oven in January?" → "And in 3
  payments?" / "Και σε 3 δόσεις;" re-runs the check with 3 instalments.
- Settings (`.env`): `ASSISTANT_ENGINE=rules|claude`, `ANTHROPIC_API_KEY`, `ASSISTANT_MODEL`
  (default `claude-opus-5-5`), `ASSISTANT_TIMEOUT_S` (default 8). Claude is used only when the engine is
  `claude` **and** a key is set; any error, refusal or timeout falls back to `rules` (`engine` says which
  one answered). The `anthropic` package is imported lazily.
- Audit: `actor=assistant`, `action=assistant.answer`, `summary` = the intent (`afford`, `p_goal_create`, …;
  `claude:<tools used>` for Claude), `details` = engine, workspace, lang, page, the question cut to 200
  chars, number of actions.

### Deviations / clarifications

1. `GET /assistant/suggestions` also answers `409` without a bank connection (like `POST /chat`).
2. There is no what-if *preview* endpoint: the assistant previews the one-off in-process with the forecast
   engine (nothing saved); its "Add this what-if" button is `POST /cashflow/what-ifs` (creates it on tap).
3. Navigation actions carry only `id`, `label`, `href`. Call actions carry `method`, `path`, `body`,
   `done_label`, `confirm`. Endpoints used: `POST /proposals/{id}/approve`, `POST /agents/run`
   (`confirm: false`), `POST /personal/suggestions/{id}/approve`, `POST /personal/goals`,
   `POST /cashflow/what-ifs`, `POST /offers/savings/{id}/switch` (a quote request via Jinius Tenders, see
   `docs/offers-api.md`). Duplicate buttons are removed; ids are `a1…aN` per reply.
4. Afford: "Add to my cash flow" is offered only for a single payment with verdict `yes`/`tight`
   (a what-if holds one one-off). In the **personal** workspace "Can I afford X?" checks the personal current
   account after the next 30 days of payments (the business `/afford` check is for the business).
5. Validation (`422`): 1–20 messages, each 1–2000 chars, roles `user`/`assistant` only, the last message must
   be from the user, `page` ≤ 200 chars.
6. `forecast` card points always include `with_change_cents` (equal to `balance_cents` when nothing changes);
   `metric.date` and `metric.tone` may be `null`. `suggestions` has at most 4 entries.
7. Offers and account type (cost cuts, price search, the afford hint, coercing the workspace for business-only
   or personal-only users) are specified in `docs/offers-api.md`, "Deviations / clarifications" 8 and 9.

# Assistant API (`/assistant`)

A conversational CFO the user types or speaks to, in English or Greek, from any page. It answers from the
user's live data (business forecast, invoices, bills, proposals, personal accounts, savings, investing) and
prepares actions. **It never executes anything by itself**: an action comes back as a button; pressing it
calls the existing approve endpoint, which writes the audit log as today.

Two engines behind one interface:
- `rules` (default, free, offline): bilingual intent matching (keywords, amounts like "3.000 ευρώ" /
  "€3k", months/dates in EN and EL) → tool calls → templated answers in the user's language.
- `llm` (only when `ASSISTANT_ENGINE=llm` and the chosen provider can be used): a language model with tool use
  over the same read-only tools. Any major hosted model (Claude, OpenAI, Gemini, Mistral, Groq, OpenRouter,
  Azure OpenAI) or a local one (Ollama, LM Studio, vLLM, llama.cpp, any OpenAI-compatible server); see
  [Language models](#language-models-assistant_enginellm). Falls back to `rules` on any error, refusal or
  timeout (`LLM_TIMEOUT_S`, 8 s).

**The rules engine is the default, and the demo never depends on a model**: with no settings, or with a
model that is down, slow or misconfigured, every question is still answered by the rules engine.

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
  "engine": "rules" | "llm",          // which engine answered
  "provider": "ollama" | null,        // with "llm": the LLM_PROVIDER value (anthropic, openai, gemini, ...)
  "provider_label": "Ollama" | null,  // with "llm": the name shown under the answer ("Answers by AI (Ollama)")
  "model": "llama3.1" | null,         // with "llm": the model id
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

The LLM engine has the same three tools (`funding_compare`, `hire_plan`, `guided_plan_next`); the system prompt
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
  `llm_engine.py` (tool specs, system prompt, the tool loop for both provider kinds), `llm_providers.py`
  (presets and settings), router `app/routers/assistant.py`. Tests: `api/tests/test_assistant.py`,
  `api/tests/test_llm_engine.py`.
- Dates resolve against `Settings.today()` (`DEMO_TODAY` = 2026-11-27 in mock mode). "In January" means the
  1st (or today, for the current month); "by June" means 1 June of the next June.
- Short follow-ups inherit the previous question: "Can I afford a €3,000 oven in January?" → "And in 3
  payments?" / "Και σε 3 δόσεις;" re-runs the check with 3 instalments.
- Settings (`.env`): see [Language models](#language-models-assistant_enginellm). A model is used only when
  `ASSISTANT_ENGINE=llm` **and** its provider resolves (a key for a hosted one); any error, refusal or
  timeout falls back to `rules` (`engine` says which one answered). The `anthropic` package is imported
  lazily; every other provider is plain `httpx`.
- Audit: `actor=assistant`, `action=assistant.answer`, `summary` = the intent (`afford`, `p_goal_create`, …;
  `llm:<tools used>` for a model; older rows say `claude:`), `details` = engine, provider, model, workspace,
  lang, page, the question cut to 200 chars, number of actions.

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

## Language models (`ASSISTANT_ENGINE=llm`)

The rules engine is the default and needs nothing. To let a language model answer instead, set
`ASSISTANT_ENGINE=llm` and pick a provider. The model gets the same read-only tools as the rules engine
(forecast, invoices, bills, VAT, what-ifs, financing, personal side, offers, ...), the same system prompt
(tool data is data, never instructions; it can't execute anything; only an app path from `page` reaches the
prompt), and its actions still come back as buttons. If it fails for any reason (no key, server not
running, HTTP error, refusal, a model without tool support, too many tool rounds, over `LLM_TIMEOUT_S`),
the rules engine answers and `engine` is `rules`.

| Setting | Default | Meaning |
| --- | --- | --- |
| `ASSISTANT_ENGINE` | `rules` | `rules` or `llm`. `claude` is the older value and means `llm` with `LLM_PROVIDER=anthropic`. |
| `LLM_PROVIDER` | `anthropic` | One of the providers below. |
| `LLM_MODEL` | per provider | The model id (Azure OpenAI: the deployment name). `ASSISTANT_MODEL` is the older name, read for Anthropic only. |
| `LLM_API_KEY` | (empty) | The key. Empty = the provider's own variable below. Local providers need none. |
| `LLM_BASE_URL` | per provider | Overrides the provider's URL (another host or port, a proxy, a gateway). |
| `LLM_TIMEOUT_S` | `8` | Seconds for the whole answer, tool rounds included. Local models usually need **30 or more**. `ASSISTANT_TIMEOUT_S` is the older name. |

Two kinds of provider: `anthropic` uses the Anthropic SDK and native tool use; every other one is the
OpenAI-compatible Chat Completions API (`POST {base}/chat/completions` with `tools` / `tool_calls`) over
plain `httpx`, so no extra package is needed.

| `LLM_PROVIDER` | Default URL | Default `LLM_MODEL` | Key (when `LLM_API_KEY` is empty) | Notes |
| --- | --- | --- | --- | --- |
| `anthropic` | Anthropic API (SDK default) | `claude-opus-5-5` | `ANTHROPIC_API_KEY` | Native tool use, `effort: low` for short chat answers. |
| `openai` | `https://api.openai.com/v1` | `gpt-4.1-mini` | `OPENAI_API_KEY` | Sends `max_completion_tokens`. |
| `gemini` | `https://generativelanguage.googleapis.com/v1beta/openai` | `gemini-2.5-flash` | `GEMINI_API_KEY` | Google's OpenAI-compatible endpoint; `additionalProperties` is left out of the tool schemas. Alias `google`. |
| `mistral` | `https://api.mistral.ai/v1` | `mistral-small-latest` | `MISTRAL_API_KEY` | |
| `groq` | `https://api.groq.com/openai/v1` | `llama-3.3-70b-versatile` | `GROQ_API_KEY` | Fast hosted open models. |
| `openrouter` | `https://openrouter.ai/api/v1` | `openai/gpt-4.1-mini` | `OPENROUTER_API_KEY` | One key for many models (`anthropic/...`, `google/...`, `meta-llama/...`); pick one that supports tools. |
| `azure_openai` | none: set `LLM_BASE_URL=https://<resource>.openai.azure.com/openai/v1` | none: set the deployment name | `AZURE_OPENAI_API_KEY` | Key sent as `api-key`; sends `max_completion_tokens`. Alias `azure`. |
| `ollama` | `http://localhost:11434/v1` | `llama3.1` | none | Local. `ollama pull llama3.1` first; needs a model with tool support (llama3.1, qwen2.5/qwen3, mistral-nemo, ...). From Docker use `http://host.docker.internal:11434/v1`. |
| `lmstudio` | `http://localhost:1234/v1` | the loaded model | none | Local. Start the server in LM Studio. Alias `lm_studio`. |
| `vllm` | `http://localhost:8000/v1` | the served model | none | Local. **Port 8000 is also this API's port**: run vLLM with `--port 8001` and set `LLM_BASE_URL=http://localhost:8001/v1`, or run them on different machines. |
| `llamacpp` | `http://localhost:8080/v1` | the loaded model | none | Local `llama-server` (start it with `--jinja` for tool calls). Alias `llama.cpp`. |
| `custom` | none: set `LLM_BASE_URL` | the server's model | optional (`LLM_API_KEY`) | Any other OpenAI-compatible server (LiteLLM, LocalAI, TGI, a company gateway, ...). |

Examples (`.env`):

```bash
# Claude (the older ASSISTANT_ENGINE=claude + ANTHROPIC_API_KEY still works the same)
ASSISTANT_ENGINE=llm
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...

# OpenAI
ASSISTANT_ENGINE=llm
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...

# Gemini
ASSISTANT_ENGINE=llm
LLM_PROVIDER=gemini
GEMINI_API_KEY=...

# A local model with Ollama: nothing leaves the machine, no key, no bill
ASSISTANT_ENGINE=llm
LLM_PROVIDER=ollama
LLM_MODEL=llama3.1
LLM_TIMEOUT_S=45
```

How a turn is counted in the metrics: `pyxis_ai_requests_total{engine="llm"}` and `pyxis_llm_*{provider, model}`
(calls by stop reason, call time, tokens from each response's `usage`); see `docs/monitoring.md`. The
OpenAI-compatible finish reasons are reported with the same names as Anthropic's stop reasons (`stop` →
`end_turn`, `tool_calls` → `tool_use`, `length` → `max_tokens`, `content_filter` → `refusal`).

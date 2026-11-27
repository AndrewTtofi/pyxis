# Guided plans

When the owner accepts a recommendation ("finance the oven and hire a baker", "save for a home deposit,
then a mortgage"), Pyxis turns it into a **guided plan**: a short numbered checklist that says what to do,
how, who does it and by when, with one button per step. Steps unlock in order and are tracked to done.

## Interface (reuse this)

**Python** (`api/app/plans_guided/`):

```python
from app.plans_guided import service as guided
from app.plans_guided.engine import StepAction, StepSpec

row = guided.create_plan(
    db,
    kind="personal.home_deposit",            # free text, ≤ 40 chars
    workspace="personal",                     # "business" | "personal"
    title="Buy your first home", title_el="Το πρώτο σας σπίτι",
    summary="…", summary_el="…",              # one plain sentence each (optional)
    source="personal",                        # which feature made it
    dedupe_key="personal:home:2027",          # an active plan with this key is returned as it is
    context={"target_cents": 4_000_000},      # anything the feature wants back later
    steps=[
        StepSpec(
            id="save", who="you", due=date(2027, 6, 30),
            title="Save €40,000", title_el="Μαζέψτε 40.000 €",
            how="A standing order moves €650 on the 1st.", how_el="…",
            action=StepAction(label="Set it up", label_el="Ρύθμιση", href="/personal/goals"),
            # or an API call the owner confirms: method="POST", path="/personal/goals/3/standing-order"
            done_when="goal_reached",         # optional automatic check (see below)
            draft=None, draft_el=None,        # optional text to copy (job ad, reference)
        ),
        …
    ],
)
db.commit()  # create_plan audits; the caller commits
```

- `who`: `"you" | "pyxis" | "boc" | "jinius"` (shown as You / Pyxis / Bank of Cyprus / Jinius, EN and EL).
- Automatic steps: `guided.register_check("goal_reached", fn)` with `fn(db, plan_row) -> bool` (read only).
  The ready step is ticked off as soon as its check returns True (audited as `actor="system"`).
- Side effects: `StepSpec(on_done="funding_hire")` + `guided.register_on_done("funding_hire", fn)` with
  `fn(db, plan_row, step)`; it runs once the step is done (by the owner or a check) and audits its own writes. The
  funding plan uses it to put the new baker on the payroll staff list (`app/staff/service.add_hire`), so the next
  Bank of Cyprus payroll payment and the staff invitation include them.
- `guided.next_out(db, workspace)` returns the active plan's next step (Home and the assistant use it).
- Statuses: the first not-done step is `ready`, the ones after it `locked`, finished ones `done`. Only the
  ready step can be completed (`409` otherwise, with "Do step N first" in EN/EL). A plan is `done` when every
  step is, or `cancelled` when the owner stops it.

**HTTP** (`api/app/routers/plans.py`), all writes audited:

| Method | Path | What |
| --- | --- | --- |
| GET | `/plans?workspace=business` | Every plan, newest first, with steps |
| GET | `/plans/next?workspace=business` | `{"next": {plan_id, title, title_el, done, total, step}}` or `{"next": null}` |
| GET | `/plans/{id}` | One plan |
| POST | `/plans/{id}/steps/{step_id}/complete` | Tick the ready step off |
| POST | `/plans/{id}/cancel` | Stop the plan |

**Web**: `web/components/guided/guided-plan.tsx` (`<GuidedPlan plan={…} onChange={…} />`) renders any plan;
`/plans` lists them; Home shows the active plan's next step first. **iOS**: `GuidedPlanView` in
`ios/Pyxis/Features/Business/GuidedPlanView.swift`. **Assistant**: "what's next?" / «ποιο είναι το επόμενο
βήμα;» answers with the next step and its button (rules engine), and the Claude engine has a
`guided_plan_next` tool.

Storage: one `guided_plans` row per plan (migration `a9d3f1c7e2b4`), steps in its JSON `data`.

## The funding plan (first user)

Accepting "finance the oven and hire a baker" (`POST /funding/accept`, the Funding agent's proposal) creates
this plan, with dates worked out from the comparison:

1. Get pre-approved by Bank of Cyprus (you; button → the loan flow with the oven prefilled; ticks itself off
   when the application is sent)
2. Accept the bank's offer (you; ticks itself off when accepted)
3. Order the oven on Jinius (you + Jinius; delivery date)
4. Book the installation and stop the old oven's service contract with Kition (you)
5. Post the job ad (Pyxis drafts it in English and Greek; copy and share)
6. Hire and add the baker to the Bank of Cyprus payroll (you; button → payroll)
7. Invite them to Pyxis and a free BoC salary account (you; button → staff invite)
8. Check in after the first month: did sales go up? (Pyxis compares actual with the plan)

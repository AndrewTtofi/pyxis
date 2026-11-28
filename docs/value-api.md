# Money Pyxis found you (`GET /value`)

The reason to keep using Pyxis, in euros: what the owner said yes to, and what more is waiting.
Read only (no audit entry, nothing executes). `409` without a bank connection, like every page.
Code: `api/app/value.py`, `api/app/routers/value.py`. Shown as a card on business Home and
personal Home (web `components/value/found-card.tsx`, iOS `FoundCard`).

`GET /value?workspace=business|personal`

```jsonc
{
  "found_year_cents": 267171,
  "items": [
    { "source": "offers",          // offers | plan | growth | suggestion | tip
      "ref": "sw-flour-t55",       // the offer, proposal kind, application ref or suggestion id
      "label": "Flour T55 from Akamas Mills", "label_el": "Αλεύρι τύπου 55 από Akamas Mills",
      "yearly_cents": 266400,
      "kind": "saved",             // saved | avoided | earned
      "basis": "expected",         // exact | estimate | expected
      "at": "2026-11-28T10:12:00+00:00",  // when the owner decided (audit log / proposal)
      "href": "/offers" }
  ],
  "waiting_cents": 291000, "waiting_count": 5,
  "waiting": [ /* same shape: open ideas with a stated yearly figure */ ],
  "next": { "label": "Ask Machairas Creamery for prices: butter", "label_el": "...", "href": "/offers" },
  "sooner_cents": 278000,          // business: money reminders brought in sooner (shown, not counted)
  "explain": "...", "explain_el": "..."
}
```

## What counts (every euro traceable to a decision and a figure the app already showed)

| Workspace | Source | Figure | Basis |
| --- | --- | --- | --- |
| Business | Cheaper supplier asked for prices (`/offers/savings`, `switched`) | the offer's `saving_year_cents` | expected (supplier confirms) |
| Business | Executed reminders and moved bills | overdraft interest (+ arrangement fee when the gap closes) of the forecast without Pyxis's plan minus with it, at the Financing page's overdraft rate (`overdraft_interest`) | estimate (one-off, counts once) |
| Business | Growth plan applied (`/financing/growth/apply`) | `net_year_cents` (year one, after repayments) minus the supplier lever (counted as switches) | expected |
| Personal | Approved savings suggestions | `yearly_saving_cents` | exact (subscriptions), estimate (idle cash interest, round-ups, budgets) |
| Personal | Approved spending tips with a yearly figure (fuel cashback card) | `figure_cents` | expected |
| Personal | Jinius deals asked for (`/offers/savings?workspace=personal`, `switched`) | `saving_year_cents` | expected |

Never counted: VAT set aside (the tax office's money), the bridge loan (it costs interest), money
brought in sooner (already the owner's), dismissed ideas. Before any decision the card shows
"Say yes to a suggestion and Pyxis keeps count here." with the waiting ideas.

Demo (after the 3-minute flow: all plan decisions approved and flour switched): business
€2,672 a year (flour €2,664 + €8 overdraft costs avoided, estimate), 5 ideas worth €2,910 waiting.
Personal before decisions: €0 found, 11 ideas worth €2,733 waiting.

# All transactions API

Every transaction in one list, for the business (`workspace=business`) and personal (`workspace=personal`)
sides: filter, sort, page, a summary, and changing a category. The web pages are `/transactions` and
`/personal/transactions` (`web/components/transactions/all-transactions.tsx`); the iOS screen should do the same
thing. Router: `api/app/routers/transactions.py`; the rules: `api/app/categorise/listing.py`.

- Money is integer cents in EUR, signed: negative means money out. Dates are `yyyy-mm-dd`.
- Data: the business list uses the same bank data as `GET /bank/transactions` (live BoC sandbox, the demo mock, or
  an imported statement). The personal list uses the same data as `GET /personal/transactions`. Both answer
  `409 No active bank connection` until a bank is connected (or a statement is imported).
- Labels come back in English (`label`) and Greek (`label_el`). Show the one for the app language.
- Category changes affect this list, its summary and the CSV export only. The forecast and the personal budgets
  keep Pyxis's own sorting. Tell the user this in the editor ("Your forecast keeps Pyxis's own sorting").
- Every change is written to the audit log with actor `user`.

## Types (the chips) and categories

Each category belongs to exactly one type, so the per-type counts add up to the total. `expenses` is a virtual
type on top: all money out except `transfers` (moves between your own accounts and owner drawings).

| Business type | Categories |
| --- | --- |
| `expenses` Expenses / Έξοδα | (all money out except transfers) |
| `money_in` Money in / Έσοδα | `card_sales`, `cash_deposit`, `customer_receipt`, `other_income` |
| `payroll` Salaries and staff / Μισθοί και προσωπικό | `payroll`, `payroll_13th`, `social_insurance` |
| `suppliers` Suppliers / Προμηθευτές | `supplier` |
| `tax` Tax and VAT / Φόροι και ΦΠΑ | `vat` |
| `bills` Rent and bills / Ενοίκιο και λογαριασμοί | `rent`, `utilities` |
| `loans` Loans and repayments / Δάνεια και δόσεις | `loan` |
| `fees` Bank fees / Τραπεζικές χρεώσεις | `fees` |
| `cards` Card payments / Πληρωμές με κάρτα | `card_payment` |
| `transfers` Transfers / Μεταφορές | `drawings`, `transfer` |
| `other` Other / Άλλα | `other` |

| Personal type | Categories |
| --- | --- |
| `expenses` Expenses | (all money out except transfers) |
| `money_in` Money in | `income` |
| `home` Home and bills | `housing`, `bills` |
| `everyday` Day-to-day spending | `groceries`, `eating_out`, `transport`, `health`, `shopping`, `leisure` |
| `subscriptions` Subscriptions | `subscriptions` |
| `loans` Loans and repayments | `loan` |
| `fees` Bank fees | `fees` |
| `cash` Cash | `cash` |
| `transfers` Transfers | `transfers` |
| `other` Other | `other` |

Don't hard-code these: every list response carries `types` and `categories` (with labels and each category's type).

Pyxis's own category (`auto_category`) is the forecast's category, refined for loans (`loan`), card purchases
(`card_payment`), moves between accounts (`transfer`) and the Cyprus keyword rules (`api/app/categorise/rules.py`).
The owner's choice wins in this order: one transaction, then "always for this counterparty", then Pyxis.

## GET /transactions

| Query | Default | Meaning |
| --- | --- | --- |
| `workspace` | `business` | `business` or `personal` |
| `type` | (all) | a type key from the table, including `expenses` |
| `category` | (all) | a category key |
| `account` | (all) | an account id from `accounts` (business only; personal has none) |
| `from`, `to` | the last 365 days up to today | date range, inclusive (at most 730 days back) |
| `q` | | search in the description and counterparty (ignores case and Greek accents) |
| `min_cents`, `max_cents` | | on the size of the amount, in or out |
| `direction` | | `in` or `out` |
| `changed` | | `true`: only the ones the owner changed; `false`: only Pyxis's |
| `sort` | `date` | `date`, `amount` (by size, so "largest first" covers money in and out), `category` (by English label), `counterparty` (A to Z) |
| `order` | `desc` | `asc` or `desc` |
| `page`, `page_size` | `1`, `25` | `page_size` up to 100 |

Errors: `422` for an unknown type or category, or `from` after `to`; `409` when nothing is connected; `502` when the
bank fails.

Summary: `count`, `in_cents`, `out_cents`, `net_cents`, `expenses_cents` and `by_category` are for the full filter
(all pages). `by_type` ignores the `type` filter, so every chip can show its count for the other filters; the app
shows chips with `count > 0` (plus the selected one) after an "Everything" chip.

`GET /transactions?workspace=business&type=payroll&page_size=2`

```json
{
  "items": [
    {
      "id": "357012345601-TX00331",
      "date": "2026-11-25",
      "description": "Payroll, 6 employees",
      "counterparty": "Payroll",
      "amount_cents": -800000,
      "currency": "EUR",
      "account_id": "357012345601",
      "account_name": "Business Current Account",
      "auto_category": "payroll",
      "category": "payroll",
      "changed": null,
      "type": "payroll",
      "category_label": "Salaries",
      "category_label_el": "Μισθοί"
    },
    {
      "id": "357012345601-TX00330",
      "date": "2026-11-25",
      "description": "Social Insurance & GHS contributions",
      "counterparty": "Social Insurance & GHS contributions",
      "amount_cents": -200000,
      "currency": "EUR",
      "account_id": "357012345601",
      "account_name": "Business Current Account",
      "auto_category": "social_insurance",
      "category": "social_insurance",
      "changed": null,
      "type": "payroll",
      "category_label": "Social insurance and GHS",
      "category_label_el": "Κοινωνικές Ασφαλίσεις και ΓεΣΥ"
    }
  ],
  "page": 1,
  "page_size": 2,
  "total": 12,
  "page_count": 6,
  "summary": {
    "count": 12,
    "in_cents": 0,
    "out_cents": -6000000,
    "net_cents": -6000000,
    "expenses_cents": -6000000,
    "changed_count": 0,
    "by_type": [
      { "key": "expenses", "label": "Expenses", "label_el": "Έξοδα", "count": 86, "total_cents": -13920265 },
      { "key": "money_in", "label": "Money in", "label_el": "Έσοδα", "count": 248, "total_cents": 15336400 },
      { "key": "payroll", "label": "Salaries and staff", "label_el": "Μισθοί και προσωπικό", "count": 12, "total_cents": -6000000 },
      { "key": "suppliers", "label": "Suppliers", "label_el": "Προμηθευτές", "count": 48, "total_cents": -4710692 }
    ],
    "by_category": [
      { "key": "payroll", "label": "Salaries", "label_el": "Μισθοί", "type": "payroll", "count": 6, "total_cents": -4800000 },
      { "key": "social_insurance", "label": "Social insurance and GHS", "label_el": "Κοινωνικές Ασφαλίσεις και ΓεΣΥ", "type": "payroll", "count": 6, "total_cents": -1200000 }
    ]
  },
  "types": [
    { "key": "expenses", "label": "Expenses", "label_el": "Έξοδα" },
    { "key": "money_in", "label": "Money in", "label_el": "Έσοδα" }
  ],
  "categories": [
    { "key": "card_sales", "label": "Card sales", "label_el": "Πωλήσεις με κάρτα", "type": "money_in" },
    { "key": "payroll", "label": "Salaries", "label_el": "Μισθοί", "type": "payroll" }
  ],
  "accounts": [
    { "id": "357012345601", "name": "Business Current Account" },
    { "id": "357012345602", "name": "Business Savings" }
  ],
  "date_from": "2025-11-27",
  "date_to": "2026-11-27"
}
```

(`by_type`, `types` and `categories` are shortened here; the API always returns every entry.)

Row fields: `id` is opaque (send it back as is, URL-encoded). `counterparty` is the name to show; `changed` is `null`
(Pyxis's choice), `"transaction"` (changed by you, show "Changed by you") or `"counterparty"` (a rule, show
"Always for {counterparty}"). Personal rows have `account_id` and `account_name` `null`.

## PUT /transactions/{id}/category

Body: `{"workspace": "business", "category": "card_payment", "always": true}`

- `always: false`: only this transaction. Picking Pyxis's own category again removes the change.
- `always: true`: a rule for every transaction with this counterparty, past and future (replaces a one-off choice on
  this transaction).

Answer: the updated row and what it was before, for "Undo".

```json
{
  "item": {
    "id": "357012345601-TX00321",
    "date": "2026-11-20",
    "description": "Lemesos Packaging Ltd",
    "counterparty": "Lemesos Packaging Ltd",
    "amount_cents": -38450,
    "currency": "EUR",
    "account_id": "357012345601",
    "account_name": "Business Current Account",
    "auto_category": "supplier",
    "category": "card_payment",
    "changed": "counterparty",
    "type": "cards",
    "category_label": "Card payments",
    "category_label_el": "Πληρωμές με κάρτα"
  },
  "previous": { "category": "supplier", "changed": null }
}
```

Errors: `422` unknown category (or a category of the other workspace), `404` unknown transaction.
Audit: `transactions.category.changed` or `transactions.rule.saved`.

**Undo** (what the web app does): if `previous.changed` is `null`, call `DELETE …/category`; otherwise `PUT` the
previous category back with `always: previous.changed == "counterparty"` (when the change made a rule over a
one-off choice, `DELETE` first, then `PUT`).

## DELETE /transactions/{id}/category?workspace=business&rule=true

Back to Pyxis's choice. Drops the one-off choice and, when the row was sorted by a rule and `rule=true` (default),
that rule too. Answer: same shape as PUT. Audit: `transactions.category.reset` (only when something was removed).

## GET /transactions/rules?workspace=business

```json
[
  {
    "id": 3,
    "counterparty": "Lemesos Packaging Ltd",
    "category": "card_payment",
    "category_label": "Card payments",
    "category_label_el": "Πληρωμές με κάρτα",
    "updated_at": "2026-11-28T17:02:11.412000+00:00"
  }
]
```

## DELETE /transactions/rules/{rule_id}

`{"status": "removed"}`; `404` when unknown. Audit: `transactions.rule.removed`.

## GET /transactions/export.csv

The same query as the list (no paging): every matching row as CSV (UTF-8 with BOM, so Excel shows Greek),
`Content-Disposition: attachment; filename="pyxis-business-transactions.csv"`.

```
date,counterparty,description,amount_eur,category,type,changed
2026-11-25,Payroll,"Payroll, 6 employees",-8000.00,Salaries,payroll,
```

## Storage

Table `transaction_category` (migration `b4d8e2f6a3c1`): `workspace`, `scope` (`transaction` | `counterparty`),
`key` (the transaction id, or the normalised counterparty), `category`, `label`. Cleared by `POST /demo/reset`.

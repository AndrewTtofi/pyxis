# Your own data: data sources and statement import

Pyxis started as a scripted demo (Maria's Bakery, Maria Georgiou). This contract describes how
a **Bank of Cyprus customer** uses it on their own numbers today. The target is the BoC Open
Banking (PSD2) connection; until that is live, the instant fallback is **statement upload**:
export a CSV or OFX file from 1bank and drop it on `/import` ("Upload your Bank of Cyprus
statement (1bank export)"). The BoC PSD2 client keeps working where credentials exist.

Money is integer cents in EUR. Every user-facing text is English and Greek (`*_el`).

## 1. Data source per workspace

There are two workspaces, `business` and `personal`. Each has one source:

| source   | business side                                           | personal side                               |
| -------- | ------------------------------------------------------- | ------------------------------------------- |
| `demo`   | `MockBankClient` + `MockJiniusClient` (Maria's Bakery)  | scripted scenario (Maria Georgiou)          |
| `boc`    | `BocSandboxClient` + `JiniusApiClient`                  | (no personal BoC feed yet: same as `demo`)  |
| `import` | `ImportedBankClient` (table `imported_transaction`) + an empty Jinius (no invoices, no bills) unless `JINIUS_API_KEY` and `JINIUS_API_BASE_URL` are set | built from the imported transactions |

Stored in a single JSON row, table `data_source_state` (model `DataSourceState`, like
`PersonalState`):

```jsonc
{
  "business": {
    "source": "import",
    "imported_at": "2026-11-27T10:00:00+00:00",
    "version": "b1f0…",                // changes on every commit/delete (cache key)
    "files": [ { "name": "cafe.csv", "format": "csv", "preset": "generic", "rows": 412 } ],
    "accounts": {                       // per imported account
      "current": { "name": "Current account", "kind": "current", "currency": "EUR",
                    "iban_masked": "", "balance_cents": 1234500, "balance_from": "file" }
    }
  },
  "personal": { "source": "demo" }
}
```

- No row, or no key for a workspace → the **default**: `demo` when `MOCK_MODE=true`, else `boc`.
- `GET /import/status` returns both workspaces' source and summary (never the transactions).
- The per-request dependencies `get_bank_client` / `get_jinius_client` (`app/integrations/factory.py`)
  read this row, so every existing router (forecast, agents, afford, reports, brief, alerts,
  assistant, growth) uses the right client without changes.
- `Settings.today(workspace)` is the pinned `DEMO_TODAY` only when that workspace's source is
  `demo` in `MOCK_MODE`; otherwise it is the real date.
- Connection rule: a workspace with source `import` counts as connected (no BoC consent needed).
  `/bank/status` reports `connected: true` and `source: "import"` when the business side is
  imported, or when the personal side is imported and no bank is linked.
- What the owner manages (`business_profile.account_type`) follows the imports: after a commit or
  delete it is set to the imported workspaces (`business`, `personal` or `both`); with no import
  left it goes back to `both` (the demo default). This keeps Maria's demo data out of a real
  user's other side.
- Switching a personal source (commit or delete) clears `personal_state` (suggestion decisions,
  goals, moves): they belonged to the other data. An imported personal side starts with no goals.
- `POST /demo/reset` (MOCK_MODE only) deletes imported transactions and the source row as well:
  everything is back to the demo, exactly as before.

## 2. Statement import API (`/import`)

All writes are audit-logged (`actor: "user"`).

### `POST /import/preview` (multipart)

Fields: `file` (required), `workspace` = `business` | `personal` (required), optional
`mapping` (JSON string, same shape as below).

```jsonc
{
  "workspace": "personal",
  "file_name": "statement.csv",
  "format": "csv",                       // csv | ofx
  "preset": "boc_1bank",                 // always the Bank of Cyprus 1bank export
  "looks_like_boc": true,                // false → a warning, never a hard failure
  "encoding": "cp1253",
  "delimiter": ";",
  "headers": ["Ημερομηνία", "Περιγραφή", "Χρέωση", "Πίστωση", "Υπόλοιπο"],
  "mapping": {                           // column NAMES from `headers` (null = not used)
    "date": "Ημερομηνία", "description": "Περιγραφή",
    "amount": null, "debit": "Χρέωση", "credit": "Πίστωση",
    "balance": "Υπόλοιπο", "counterparty": null, "account": null, "currency": null
  },
  "date_format": "dd/mm/yyyy",           // dd/mm/yyyy | mm/dd/yyyy | yyyy-mm-dd | dd.mm.yyyy | dd-mm-yyyy
  "decimal": "comma",                    // comma (1.234,56) | point (1,234.56)
  "account": { "id": "current", "name": "Current account", "kind": "current", "currency": "EUR" },
  "row_count": 214,                      // rows parsed
  "skipped": 2,                          // rows that could not be parsed (see warnings)
  "date_from": "2026-06-01", "date_to": "2026-11-26",
  "rows": [                              // first 20 parsed rows, file order
    { "date": "2026-11-26", "description": "ALPHAMEGA STROVOLOS", "counterparty": "Alphamega",
      "amount_cents": -4523, "balance_cents": 584000, "category": "groceries" }
  ],
  "warnings": [ { "code": "skipped_rows", "en": "2 rows had no valid date and were skipped",
                  "el": "2 γραμμές δεν είχαν έγκυρη ημερομηνία και παραλείφθηκαν" } ]
}
```

`422` with `detail` (EN) when the file can't be read or no date/amount column is found
(`{"detail": "...", "detail_el": "..."}` in `detail` as an object). `413` above 5 MB.
`415` for anything but CSV/TXT/OFX/QFX.

### `POST /import/commit` (multipart)

Same fields as preview plus optional overrides: `mapping` (JSON), `date_format`, `decimal`,
`account_name`, `account_kind` (`current` | `savings` | `card`), `balance_cents` (the account's
balance today, when the file has no balance column).

Stores the parsed rows in `imported_transaction` (replacing earlier rows of the **same account**
in that workspace, so re-uploading a newer export doesn't duplicate), switches the workspace's
source to `import`, records `import.committed`, and returns
`{ "workspace", "source": "import", "rows", "accounts", "date_from", "date_to" }`.

### `DELETE /import?workspace=business|personal`

Deletes that workspace's imported transactions, resets it to its default source (demo in
MOCK_MODE), records `import.deleted`. Returns the new status. Idempotent.

### `GET /import/status`

`{ "business": { "source", "rows", "accounts": [...], "date_from", "date_to", "imported_at" },
   "personal": {...}, "mock_mode": true }`

### Limits and safety

- 5 MB per file, 50,000 rows, extensions/types `.csv .txt .ofx .qfx` only (`415` otherwise).
- Parsed as text with the stdlib `csv` module and a small regex/tag OFX reader. Nothing is
  executed or evaluated; formulas (`=…`) are stored as plain text and never interpreted.
- Stored only in this deployment's Postgres. Delete any time (`DELETE /import`).

## 3. Formats

**CSV**: delimiter auto-detected among `,` `;` tab; encodings tried in order utf-8-sig, utf-8,
cp1253 (Greek Windows), latin-1. Header row found within the first 15 lines. Headers matched
case- and accent-insensitively, EN and EL:

| field        | headers recognised (examples)                                                     |
| ------------ | --------------------------------------------------------------------------------- |
| date         | Date, Transaction date, Posting date, Value date, Started Date, Ημερομηνία, Ημ/νία, Ημερομηνία συναλλαγής, Ημερομηνία αξίας |
| description  | Description, Details, Narrative, Reference, Payee, Περιγραφή, Αιτιολογία, Λεπτομέρειες |
| amount       | Amount, Value, Ποσό, Ποσό συναλλαγής                                              |
| debit        | Debit, Withdrawal, Money out, Paid out, Χρέωση, Χρεώσεις, Ανάληψη                 |
| credit       | Credit, Deposit, Money in, Paid in, Πίστωση, Πιστώσεις, Κατάθεση                  |
| balance      | Balance, Running balance, Υπόλοιπο                                                |
| counterparty | Counterparty, Beneficiary, Payee name, Δικαιούχος, Αντισυμβαλλόμενος              |

Amounts: one signed column, or debit + credit columns (debit may be written positive or
negative). Decimal comma (`1.234,56`) or point (`1,234.56`) detected from the values; `€`,
spaces, trailing `-`/`CR`/`DR` and parentheses handled. Dates: `dd/mm/yyyy`, `dd-mm-yyyy`,
`dd.mm.yyyy`, `yyyy-mm-dd` (with or without time), 2-digit years; `mm/dd/yyyy` only when no
value has a day above 12 that contradicts it (day-first wins on ambiguity: Cyprus convention).

**OFX / QFX** (SGML 1.x and XML 2.x, as 1bank exports): `<STMTTRN>` (`DTPOSTED`, `TRNAMT`, `NAME`, `MEMO`,
`FITID`), `<LEDGERBAL><BALAMT>`, `<ACCTID>`, `<ACCTTYPE>`, credit-card statements as `card`.

### Bank of Cyprus 1bank export

Statement import is scoped to **Bank of Cyprus** (preset `boc_1bank`, the only one). BoC's help
page confirms that 1bank saves transaction history as PDF, XLSX, CSV, QIF and **OFX** (max
10,000 transactions):

| format | status |
| ------ | ------ |
| OFX from 1bank | Standard OFX, so the parser is reliable: **the recommended route**. |
| CSV from 1bank | BoC doesn't publish the column layout, so the expected headers (Greek `Ημερομηνία / Περιγραφή / Χρέωση / Πίστωση / Υπόλοιπο` or English `Date / Description / Debit / Credit / Balance`, decimal comma, `dd/mm/yyyy`) are **unverified**. Auto-detect finds the columns by header, wherever they sit, and every guess shows in the preview, editable column by column. |

A file that doesn't look like a BoC export (no BoC-style headers, no `CY…0002…` IBAN / BoC
OFX `BANKID`) still imports, with a warning (`code: "not_boc"`). It's never a hard failure.

## 4. Categories and recurring payments (`app/categorise/`)

Rules (EN + EL, case/accent-insensitive) map a description to a personal category
(`income, housing, groceries, eating_out, transport, bills, subscriptions, health, shopping,
leisure, transfers, fees, cash, other`) and a business category (the forecast's own:
`card_sales, cash_deposit, customer_receipt, payroll, social_insurance, vat, rent, utilities,
fees, drawings, supplier, other_income`). Cyprus merchants covered include Alphamega,
Sklavenitis, Lidl, Metro, Athienitis, Papantoniou, Petrolina/EKO/ESSO/Shell/AGIP, EAC/ΑΗΚ, Water
Board/ΣΥΛ, CYTA/Epic/Cablenet/PrimeTel, Wolt/Foody/Bolt, Netflix/Spotify/Disney+/gyms, Social
Insurance/Κοινωνικές Ασφαλίσεις, Tax Department/ΦΠΑ/VAT, JCC/Viva/SumUp/Worldline settlements.

Recurring detection: same counterparty, at least 3 payments, a median gap of ~7 days (weekly) or
~30 days (monthly), amounts within ±15% of the median. Recurring outflows in `subscriptions` are
the subscriptions list; every recurring flow (salary included) projects the next 30 days of
"upcoming". Subscriptions are flagged `duplicate` (two series with the same merchant) and
`price_rise` (latest charge ≥5% above the previous one).

## 5. What works on imported data

**Personal**: accounts and balances (file's balance column, else the balance you type, else the
running sum), monthly spending by category, budgets defaulting to the 3-month average,
subscriptions, upcoming payments, goals, investing, and generic suggestions: duplicate
subscriptions, price rises, "still using your gym?", categories trending up (budget at the
3-month average), round-ups, idle cash vs a 3-month safety net. A bank statement can't show
whether a subscription is used, so "unused" is never claimed; the gym suggestion asks.
Names: the profile's owner name, else no name ("Good morning").

**Business**: forecast from the imported history: card settlements forecast with Holt-Winters
(no bakery seasonality), other money in projected at its recent weekly average, recurring costs,
13th salary, VAT estimate. No invoices or bills (unless Jinius is configured), so the collections
and payments agents propose nothing; the financing agent can still offer a bridge if a gap shows.
No Smart Nicosia signal (it belongs to the demo bakery).

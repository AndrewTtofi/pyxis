# Staff get Pyxis free (`/staff`)

"Every small business brings its staff." The owner already pays her staff as one Bank of Cyprus
payroll payment ([banking-api.md](banking-api.md), B4). Pyxis offers each of them a free personal
Pyxis and a Bank of Cyprus salary account. Code: `api/app/routers/staff.py`,
`api/app/staff/service.py`, figures in `api/app/staff/incentives.py` (illustrative).

1. **Consent.** The owner types only a name and a phone number or email per person. Salaries,
   IBANs and anything else from the payroll are never shared.
2. **Invitations.** A plain EN/EL text with a personal link (`/join/<code>`), sent through
   WhatsApp, Viber or email from the owner's own phone (the web share bar). Pyxis sends nothing.
3. **Join.** The employee opens the link (public page), joins, and is offered a free BoC salary
   account. Opening it (demo: name, phone, consent; no ID numbers) switches that person's line in
   the owner's next payroll payment to the new account.

Everything is in one `staff_state` row and every step is audited. The account opening is a mock:
no real account is opened.

## Owner (needs the business connection, `409` otherwise)

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/staff` | `{business, payroll_paid, consent, people, counts, package, owner_benefit, headline(_el)}`. Each person: `{id, name, bank: "boc"\|"other", status: "not_invited"\|"invited"\|"joined"\|"account_opened", contact, channel, code, link, invited_at, joined_at, account_opened_at, payroll_switched, text_en, text_el}`. `counts`: `{total, invited, joined, accounts_opened, at_boc, switched}` |
| POST | `/staff/invitations` | The owner's consent tap. Body `{consent: true, people: [{id, contact}], lang}` (max 50). `422` without consent. Re-inviting someone keeps their code |
| POST | `/staff/demo-joins` | Demo control: the invited staff join, and all but one of those at other banks open a salary account, so the counts and the fee waiver move |

## Employee (public: the code is the key, no login)

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/staff/join/{code}` | The join page: first name, employer, the package, the steps. No salary |
| POST | `/staff/join/{code}` | Join |
| POST | `/staff/join/{code}/account` | "Open my Bank of Cyprus account" (demo). Body `{name, phone, consent: true}`. `422` without consent |

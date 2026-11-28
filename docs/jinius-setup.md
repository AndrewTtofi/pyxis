# Connect Pyxis to Jinius (integration environment)

Do this yourself. Registration asks for your own e-mail and identity details, so nobody else can
do it for you. It takes about 15 minutes, plus the wait for Jinius to approve the legal entity.
(Already done on 2026-11-28 for our team account.)

## 1. Register a user

1. Go to **https://b2b.integration.platform.cy/** and click **Sign Up**.
2. Fill in the form. Any test data works, **except the e-mail**: it must be real, because Jinius
   e-mails you a verification link.
3. Click **Register**, choose a password and **Submit**.
4. Open the verification e-mail and click the link. It can take a few minutes to arrive.

## 2. Register a legal entity (your test company)

1. Once you're signed in, choose **Legal Entity**.
2. Pick a company name and trading name that are clearly yours, such as "Pyxis Test Bakery Ltd".
3. VAT number, company registration number and tax id have format rules and must be unique.
   **Write all three down with the company name.** Pyxis and the other test entities use them to
   find you.
4. Click **Continue** and choose the **Enterprise** subscription. It enables every feature,
   including the API.
5. Upload any files where documents are asked for.
6. Bank details:
   - Use a correctly formatted IBAN. You can generate one with any account number at
     https://www.bankofcyprus.com/en-gb/Personal/the-bank/iban-calculator/
   - Use the Bank of Cyprus BIC `BCYPCY2N`.
   - Tick the box and **Submit**.
7. The entity is now **Pending**. **Message the Jinius team to approve it.** After approval,
   refresh and the Jinius B2B platform appears.

## 3. Create the client id and secret

1. From the menu icon, open **Settings**, then the **Developer** tab, and click **Create**.
2. Copy the **Client Id** and **Client Secret**. Treat the secret like a password.

## 4. Fill in `.env` (repo root, never committed)

```dotenv
JINIUS_API_BASE_URL=https://api.integration.platform.cy
JINIUS_CLIENT_ID=<the client id>
JINIUS_CLIENT_SECRET=<the client secret>
```

You don't need a legal-entity id. The token Jinius issues already names your entity.

These are optional and have defaults (see `.env.example`):

| Variable | Default | Meaning |
| --- | --- | --- |
| `JINIUS_STORY` | `overlay` | `overlay` makes real Jinius calls but shows the demo story's invoices and bills, so the pitch holds. `off` shows your entity's own documents |
| `JINIUS_MOCK_FEATURES` | `invites,tenders,shop` | Features the Jinius API has no endpoint for keep using the mock |
| `JINIUS_REMITTANCE_MODE` | `advice` | What the supplier batch does on Jinius: `advice` validates it as a remittance file and marks Jinius invoices paid, `pay` makes Jinius pay instead of the BoC batch, `off` does nothing |
| `JINIUS_DEBTOR_ACCOUNT` | empty | The BoC account number (digits only) that pays remittances |

Real Jinius is used only with `MOCK_MODE=false`. With `MOCK_MODE=true` everything stays on the
demo data. Restart the API after you change `.env`.

## 5. Check it

- `GET /integrations` shows `"jinius": "overlay"` (or `"live"` with `JINIUS_STORY=off`).
- With `JINIUS_STORY=off`, the Invoices & bills page shows your entity's documents. A new entity
  has none.

## 6. Optional: remittances and payments through Jinius

Remittances, and paying invoices through OneBank, need **Settings → Payment Settings** linked to a
1bank account (B2B APIs). Without that, Jinius answers *"OneBank payments deactivated. Please
configure or re-authorize your OneBank payment settings"*. Pyxis then records "not validated" on
the batch and the BoC payment still goes ahead.

To see invoices flow between entities, register a second test entity (as a customer or supplier)
and issue invoices between the two. Jinius only accepts an invoice whose recipient is registered on
Jinius.

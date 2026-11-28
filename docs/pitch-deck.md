# Pyxis: the 4-minute pitch, written down

Presenter: **Andrew Ttofi**, founder. The live deck is at `/pitch` in the app: arrow keys move between slides, **N** shows these notes, **End** jumps to the close.
Demo figures come from Maria's bakery in the running app (`DEMO_TODAY` 27 Nov 2026). If `scenario.py` changes, read them again from the app.

## Who I am (say it in 10 seconds)

> I'm Andrew Ttofi. I run Nepheli Consulting, a small Cypriot company in Limassol, and I'm a platform engineer:
> I build systems that stay up. I went through the Bank of Cyprus IDEA Accelerator, so I know what an SME
> owner's evenings look like. I built Pyxis on my own, this week, on the real Bank of Cyprus and Jinius APIs.

The short version goes on the first slide. The full line goes on the close slide, next to the photo.

---

## 1. The hook (0:00–0:20)

**On screen:** Every SME in Cyprus has a bank. *Almost none has a CFO.* Pyxis is that CFO, and it makes money for the SME, the bank and Jinius at the same time.

**Say:** Read the slide slowly. Then: "I'm Andrew Ttofi. I run Nepheli Consulting, a small Cypriot company, so I know this from the inside. Most Cypriot SMEs can't afford a finance team, so the owner does the books at night. I built the CFO they can't hire, and I built it on the two networks they already use: Bank of Cyprus and Jinius."

## 2. The problem: the gap (0:20–0:45)

**On screen:** SMEs don't run out of profit. They run out of timing. A cash line that dips below zero in mid-February, where VAT, a big supplier order and late payers collide, marked *The owner finds out here*.

**Say:** "A profitable bakery can still bounce a payment. In February, VAT is due, the big quarterly supplier order lands and two customers pay late, all in the same week. The owner finds out when the payment bounces. The bank finds out last, when the account is already overdrawn, and the only products left are expensive or embarrassing."

## 3. The product (0:45–1:10)

**On screen:** A CFO in your pocket. It sees cash problems 75 days ahead, fixes them with your yes and turns them into growth. Greek or English, by voice, one tap per decision. Two phone screenshots: Home, and "Cash or loan?".

**Say:** "Pyxis connects to the SME's Bank of Cyprus account through Open Banking, and to Jinius, where its invoices and bills live. Every morning it says one thing: your cash is fine until a date, or here is the problem and the fix. Its helpers chase late payers, time supplier payments and set VAT aside. Nothing moves until the owner taps yes."

## 4. Proof: live demo (1:10–2:10)

**On screen:** Live: Maria's bakery, Nicosia. **−€4,607** short on 12 February, and Pyxis saw it in November. **€0** gap left after the free fixes and a €1,000 bridge. **+€19,087** in year one: an oven on a BoC loan, a Jinius shop and cheaper flour. The oven pays for itself in 9 months.

**Do:** switch to the app, which you reset beforehand. Then, in 60 seconds:
1. Connect Bank of Cyprus.
2. Home: "fine until 11 February, then short by €4,607".
3. Cash flow: the red dip. This is growth, not decline.
4. **Approve all.** The supplier batch goes to the BoC sandbox as a signed mass payment, and the dip shrinks to €668.
5. Apply in one tap for the €1,000 bridge.
6. Now grow: +€19,087 in year one, and the oven pays for itself in 9 months. Apply.

Skip voice if time is short. Come back to the deck on the value slide. The full route and fallbacks are in `docs/demo-script.md`.

## 5. Value: one CFO, three winners (2:10–2:45)

**On screen:**

| The SME | Bank of Cyprus | Jinius |
| --- | --- | --- |
| **+€19,087** a year, from one growth plan | **12×**: the oven loan's repayments covered from new cash | **€9,900** of marketplace sales from one bakery |
| 75 days of warning · fixes before loans · growth it can afford | Staff salary accounts · payments on its paid APIs · mortgage and car leads | E-invoices and tenders · instalments paid by BoC · suppliers invited |

**Say:** "Maria keeps €19,087 more in year one. Bank of Cyprus lends €7,500 at the right moment, with the oven loan's repayments covered 12 times by the new cash. It earns about €1,000 of interest over the loans' terms, gains salary accounts for up to four of her staff, and carries her supplier and payroll payments on its paid APIs. On the personal side, savings goals become mortgage and car leads. Jinius gains a merchant with €9,900 of marketplace sales, e-invoices that public bodies pay in 20 days, tenders that save her €2,664 a year on flour, and the suppliers she invites. Every product arrives as help, after the free fixes. That's why owners trust it."

## 6. Business model (2:45–3:05)

**On screen:** Three revenue lines from one customer.
- The SME pays a monthly subscription.
- Bank of Cyprus pays a revenue share on the loans and payments we originate.
- Jinius pays transaction fees on invoices, tenders and marketplace sales.

Households and staff use Pyxis free. They are the funnel.

**Say:** "One SME pays us three ways: its subscription, a share of every Bank of Cyprus loan and payment Pyxis originates, and Jinius fees on what flows through its network. Households and staff are free, and they become the bank's next customers."

*Illustrative only, not a forecast:* a €29 a month subscription, 10% of the bank's interest and 1% of Jinius marketplace volume come to about €490 a year for an SME like Maria.

## 7. Distribution (3:05–3:20)

**On screen:** Our partners hand us our customers. Bank of Cyprus business clients, the Jinius network, and the staff every SME brings all lead into Pyxis. Every Pyxis action earns for BoC and Jinius, so they push it.

**Say:** "We don't buy customers one by one. Bank of Cyprus offers Pyxis to its business clients, Jinius offers it to its network, and every SME invites its own staff to a free personal Pyxis and a BoC salary account. Every action Pyxis takes is a loan, a payment or an invoice for our partners, so they are our sales force."

## 8. Market (3:20–3:35)

**On screen:** Cyprus first, then Greece and the EU. **64,586** SMEs in Cyprus, **780,630** in Greece, **25.8M** in the EU. The rails are the same everywhere: open banking (PSD2) and EU e-invoicing.
*Source: European Commission, SME Performance Review 2024 (2023 estimates).*

**Say:** "There are 64,586 SMEs in Cyprus. They employ 82.7% of people in the non-financial business economy, and 93% are micro businesses. Greece has 780,630, and the EU has 25.8 million. Every EU bank must open its accounts through PSD2, and the EU's e-invoicing rules arrive in 2030, so the playbook travels: one bank and one invoicing network per country."

## 9. Why now (3:35–3:48)

**On screen:**
- Open banking works: 18 Bank of Cyprus sandbox endpoints already run live.
- E-invoicing by law: EU rules from 2030 make it the norm for B2B.
- AI can act, not just answer: it prepares the payment and waits for a yes.

Built this week: a web app, an iOS app, and portals for the bank and Jinius. Next: 1. an SME pilot, 2. the live Jinius API, 3. every BoC business client.

**Say:** "Three things just changed. Open banking works: eighteen Bank of Cyprus sandbox endpoints already run live. EU rules make e-invoicing the norm for B2B from 2030. And AI can now act, safely, behind an approval. This week I built the web app, the iOS app and the portals for the bank and Jinius. Next comes a pilot with Nicosia SMEs, then the live Jinius API, then every BoC business client."

## 10. Close (3:48–4:00)

**On screen:** *Maria found out in November, not February.* Now imagine every SME in Cyprus with a CFO, and a bank and Jinius growing with them. Andrew's photo: **Andrew Ttofi**, founder and platform engineer, CEO of Nepheli Consulting, andrewtt.com.

**Say:** Read the slide and pause. "Thank you. I'm Andrew Ttofi, founder of Nepheli Consulting and a platform engineer. I build systems that stay up, and I built Pyxis on my own, this week, on the real Bank of Cyprus and Jinius APIs. I'd love your questions."

---

## Appendix (for Q&A only)

| Slide | Use it when asked about |
| --- | --- |
| Unit economics | Revenue per SME: €348 subscription + €41 BoC interest share + €99 Jinius fees ≈ €490 a year. 1,000 BoC clients ≈ €0.49M. These are assumptions, not a forecast. |
| Trust | A yes for every action, an append-only audit log enforced by the database, revocable Open Banking consent with no bank tokens stored, and partner APIs with keys. |
| Smart Nicosia | Roadworks are priced: moving the Onasagorou works to mid-February leaves 8 businesses short instead of 13. Footfall goes into the forecast, and the data is open city data. |
| The eleven criteria | One line per criterion from the Terms, section 9. |
| Positioning | Accounting software looks back, bank apps show today and forecasting tools stop at the chart. Pyxis sees ahead, acts with a yes and funds growth through BoC and Jinius. |

Full answers to 30 likely questions are in `docs/qa-prep.md`.

"""Smart loans: gather the customer's facts, quote, apply (consent -> Bank of Cyprus partner
queue), the mock bank's auto-decision, and acceptance.

Nothing here changes the forecast until the customer accepts an offer. Then (business) the payout,
the purchase paid with it and the repayments become plan rows (`plan_adjustments`, source "loan",
kind "loan"), or (personal) the repayments join the upcoming payments (`personal_state.loans`).
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any, Literal

from fastapi import BackgroundTasks, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app import audit
from app.agents.financing import APR as BRIDGE_APR
from app.agents.financing import TERM_MONTHS as BRIDGE_TERM
from app.agents.text import day, eur
from app.config import get_settings
from app.forecast import service as fc
from app.funds import LocalizedError
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.jinius.base import JiniusClient
from app.loans import engine as E
from app.models import LoanQuote, PartnerItem, PlanAdjustment, Proposal
from app.partner import store, webhooks
from app.routers.afford import MIN_FLOOR_CENTS
from app.routers.bank import _bank_error, active_connection
from app.routers.financing import add_months, lender_view, monthly_payment, schedule
from app.routers.forecast import cash_buffer_cents

PARTNER = "boc"
KIND = "loan_application"
ACCEPTED = "accepted"
CARD_MIN_SHARE = 0.05  # a credit card's minimum monthly payment, as a share of the balance


# ---- Facts --------------------------------------------------------------------------------
async def business_facts(
    db: Session, bank: BankClient, jinius: JiniusClient
) -> tuple[E.BusinessFacts, fc.Inputs]:
    from app.routers.profile import _current, _out
    from app.routers.reports import build_report

    conn = active_connection(db)
    try:
        inputs = await fc.gather(conn.subscription_id, bank, jinius)
    except BankApiError as e:
        raise _bank_error(e) from e
    rows = fc.active_adjustments(db)
    forecast = fc.run(inputs, fc.adjustments_from_rows(inputs, rows))
    lv = lender_view(inputs.history, inputs.invoices, inputs.vat_calendar, inputs.today)
    k = build_report(inputs, []).key
    existing = 0
    for r in rows:
        if r.kind == "financing" and r.amount_cents > 0:  # the bridge, once approved
            existing += monthly_payment(r.amount_cents, BRIDGE_APR, BRIDGE_TERM)
    for item in _accepted(db, "business"):
        existing += int(item.decision.get("monthly_cents", 0))
    fixes = [
        {"title_en": p.title, "title_el": p.title_el or p.title, "cents": p.impact_cents,
         "href": "/agents"}
        for p in db.scalars(select(Proposal).where(Proposal.status == "proposed"))
        if p.agent != "financing" and p.impact_cents > 0
    ]  # fmt: skip
    if not fixes and forecast.gap_cents and not any(r.source == "agent" for r in rows):
        # The agents haven't planned yet: their free fixes come before any loan.
        fixes = [
            {"title_en": "Let Pyxis plan the free fixes for the cash gap (chase invoices, time "
             "payments, set VAT aside)",
             "title_el": "Αφήστε την Pyxis να σχεδιάσει τις δωρεάν κινήσεις για το κενό "
             "(είσπραξη τιμολογίων, χρονισμός πληρωμών, ΦΠΑ στην άκρη)",
             "cents": forecast.gap_cents, "href": "/agents"}
        ]  # fmt: skip
    profile = _out(_current(db))
    facts = E.BusinessFacts(
        today=inputs.today,
        name=profile.name or "",
        floor_cents=max(cash_buffer_cents(db), MIN_FLOOR_CENTS),
        balances=[p["balance_cents"] for p in forecast.points],
        dates=[date.fromisoformat(str(p["date"])) for p in forecast.points],
        current_lowest_cents=forecast.lowest_balance_cents,
        current_lowest_date=forecast.lowest_date,
        monthly_left_cents=k.avg_left_cents - k.avg_vat_cents,
        existing_monthly_cents=existing,
        lowest_month_share=lv.lowest_month_share,
        avg_days_late=lv.avg_days_late,
        invoices_paid=lv.invoices_paid,
        invoices_on_time=lv.invoices_paid_on_time,
        invoices_overdue=lv.overdue_count,
        has_existing_loans=lv.existing_loan_repayments or existing > 0,
        free_fixes=fixes,
    )
    return facts, inputs


def _personal_state(db: Session) -> tuple[Any, Any, dict]:
    from app.personal import engine as pe
    from app.routers.personal import _load

    row, state = _load(db)
    sc = pe.scenario(get_settings().today("personal"))
    return row, sc, state


def personal_facts(db: Session) -> E.PersonalFacts:
    from app.personal import engine as pe

    _, sc, state = _personal_state(db)
    m = pe.metrics(sc, state)
    txs = pe.transactions(sc, state)
    incomes = pe._income_by_month(txs)
    months = pe._months(sc)
    seen = [mm for mm in pe._full_months(sc.today, 6) if any(t["date"][:7] == mm for t in txs)]
    seen = seen or months
    paid = [incomes.get(mm, 0) for mm in seen if incomes.get(mm, 0) > 0]
    avg_income = round(sum(incomes.get(mm, 0) for mm in months) / len(months)) if months else 0
    spread = (max(paid) - min(paid)) / avg_income if paid and avg_income else 1.0
    bal = pe.balances(state, sc)
    card = next((a["balance_cents"] for a in pe.accounts(state, sc) if a["kind"] == "card"), 0)
    existing = round(abs(min(0, card)) * CARD_MIN_SHARE) + sum(
        int(x.get("monthly_cents", 0)) for x in state.get("loans", [])
    )
    spare = bal["cur"] - int(m["needed_30d"])
    return E.PersonalFacts(
        today=sc.today,
        name=str(sc.person.get("name", "")),
        income_monthly_cents=avg_income,
        income_months=len(paid),
        months_seen=len(seen),
        income_spread=round(spread, 3),
        free_monthly_cents=int(m["avg_saved"]),
        spare_cents=spare,
        comfortable_cents=spare - int(m["topup_min"]),
        emergency_cents=int(m["emergency"]),
        essentials_monthly_cents=int(m["essentials"]),
        existing_monthly_cents=existing,
        overdraft_days=_overdraft_days(bal["cur"], txs),
        free_fixes=[
            {"title_en": s["title"], "title_el": s["title_el"],
             "cents": s["yearly_saving_cents"], "href": "/personal/save"}
            for s in pe.suggestions(sc, state, m) if s["status"] == "proposed"
        ][:3],
    )  # fmt: skip


def _overdraft_days(current: int, txs: list[dict]) -> int:
    """Days the current account closed below zero, walking back from today's balance. Card
    purchases are paid by the monthly card repayment, so only non-card rows move it."""
    by_day: dict[str, int] = {}
    for t in txs:
        by_day[t["date"]] = by_day.get(t["date"], 0) + t["amount_cents"]
    bal, neg = current, 0
    for d in sorted(by_day, reverse=True):
        if bal < 0:
            neg += 1
        bal -= by_day[d]
    return neg


# ---- Quote --------------------------------------------------------------------------------
class FreeFix(BaseModel):
    title_en: str
    title_el: str
    cents: int
    href: str


class Affordability(BaseModel):
    cash_verdict: Literal["yes", "tight", "no"]
    recommend: Literal["cash", "fix_first", "loan"]
    headline_en: str
    headline_el: str
    detail_en: str
    detail_el: str
    # Business: lowest balance if paid in cash. Personal: what's left of the spare cash.
    cash_lowest_cents: int
    cash_lowest_date: date | None = None
    floor_cents: int
    free_fixes: list[FreeFix]


class Shared(BaseModel):
    en: list[str]
    el: list[str]
    not_shared_en: str
    not_shared_el: str


class QuoteOut(BaseModel):
    id: int
    workspace: E.Workspace
    purpose: str
    amount_cents: int
    merchant: str | None
    offer_id: str | None
    today: date
    affordability: Affordability
    options: list[E.LoanOption]
    recommended_option_id: str
    risk: E.Risk
    shared: Shared
    kind: E.LoanKind = "general"
    goal_id: int | None = None
    # kind "checkout": instalments only when they fit (grade A-C), else cash later / smaller.
    checkout: dict | None = None
    indicative_en: str | None = None
    indicative_el: str | None = None


SHARED: dict[str, Shared] = {
    "business": Shared(
        en=["Business profile: name, sector and city",
            "The 90-day cash-flow forecast and a 12-month projection with the loan",
            "The plan you've approved in Pyxis",
            "Jinius invoice payment history (summary)",
            "The purchase, the amount and the option you chose",
            "The risk grade and its reasons",
            "The application pack (PDF)"],
        el=["Προφίλ επιχείρησης: όνομα, κλάδος και πόλη",
            "Η πρόβλεψη ταμειακών ροών 90 ημερών και πρόβλεψη 12 μηνών με το δάνειο",
            "Το πλάνο που έχετε εγκρίνει στην Pyxis",
            "Ιστορικό πληρωμών τιμολογίων Jinius (σύνοψη)",
            "Η αγορά, το ποσό και η επιλογή σας",
            "Ο βαθμός κινδύνου και οι λόγοι του",
            "Ο φάκελος της αίτησης (PDF)"],
        not_shared_en="Never shared: ID numbers, passwords or full bank statements.",
        not_shared_el="Δεν κοινοποιούνται ποτέ: αριθμοί ταυτότητας, κωδικοί ή πλήρεις "
        "κινήσεις λογαριασμών.",
    ),
    "personal": Shared(
        en=["Your name (no ID numbers)",
            "Income and spending summary (monthly totals)",
            "Existing commitments",
            "The purchase, the amount and the option you chose",
            "The risk grade and its reasons",
            "The application pack (PDF)"],
        el=["Το όνομά σας (χωρίς αριθμό ταυτότητας)",
            "Σύνοψη εισοδήματος και εξόδων (μηνιαία σύνολα)",
            "Υφιστάμενες υποχρεώσεις",
            "Η αγορά, το ποσό και η επιλογή σας",
            "Ο βαθμός κινδύνου και οι λόγοι του",
            "Ο φάκελος της αίτησης (PDF)"],
        not_shared_en="Never shared: ID numbers, passwords or full bank statements.",
        not_shared_el="Δεν κοινοποιούνται ποτέ: αριθμοί ταυτότητας, κωδικοί ή πλήρεις "
        "κινήσεις λογαριασμών.",
    ),
}  # fmt: skip


def _affordability_business(f: E.BusinessFacts, amount: int, purpose: str) -> Affordability:
    verdict, worst, worst_day = E.cash_verdict(f, f.today, amount)
    fixes = [FreeFix(**x) for x in f.free_fixes]
    recommend = "cash" if verdict == "yes" else "fix_first" if fixes else "loan"
    lead_en, lead_el = f"{purpose}, {eur(amount)}", f"{purpose}, {eur(amount, 'el')}"
    if verdict == "yes":
        h = ("Pay cash: you can afford it.", "Πληρώστε μετρητά: μπορείτε να το αντέξετε.")
        d = (
            f"{lead_en}: paying cash today keeps the balance above {eur(worst)} (lowest on "
            f"{day(worst_day)}), over your {eur(f.floor_cents)} floor. A loan would only add "
            "interest.",
            f"{lead_el}: με μετρητά σήμερα το υπόλοιπο μένει πάνω από {eur(worst, 'el')} "
            f"(χαμηλότερο στις {day(worst_day, 'el')}), πάνω από το όριο των "
            f"{eur(f.floor_cents, 'el')}. Ένα δάνειο θα πρόσθετε μόνο τόκους.",
        )
    else:
        short = (
            f"would take the balance to {eur(worst)} on {day(worst_day)}",
            f"θα έριχνε το υπόλοιπο στα {eur(worst, 'el')} στις {day(worst_day, 'el')}",
        )
        h = (
            (
                "Spread it: cash would dip under your floor.",
                "Σε δόσεις: τα μετρητά θα έπεφταν κάτω από το όριό σας.",
            )
            if verdict == "tight"
            else (
                "Don't pay cash: it would leave you short.",
                "Όχι μετρητά: θα σας έλειπαν χρήματα.",
            )
        )
        d = (
            f"{lead_en}: paying cash today {short[0]}.",
            f"{lead_el}: με μετρητά σήμερα {short[1]}.",
        )
        if fixes:
            total = sum(x.cents for x in fixes)
            d = (
                d[0] + f" First, the free fixes: {len(fixes)} open plan actions worth "
                f"{eur(total)}. Then a Bank of Cyprus loan for the rest.",
                d[1] + f" Πρώτα οι δωρεάν κινήσεις: {len(fixes)} ανοιχτές ενέργειες του "
                f"πλάνου αξίας {eur(total, 'el')}. Μετά ένα δάνειο Τράπεζας Κύπρου.",
            )
    return Affordability(cash_verdict=verdict, recommend=recommend, headline_en=h[0],  # type: ignore[arg-type]
                         headline_el=h[1], detail_en=d[0], detail_el=d[1], cash_lowest_cents=worst,
                         cash_lowest_date=worst_day, floor_cents=f.floor_cents, free_fixes=fixes)  # fmt: skip


def _affordability_personal(f: E.PersonalFacts, amount: int, purpose: str) -> Affordability:
    verdict = ("yes" if amount <= f.comfortable_cents else
               "tight" if amount <= f.spare_cents else "no")  # fmt: skip
    fixes = [FreeFix(**x) for x in f.free_fixes]
    recommend = "cash" if verdict == "yes" else "loan"
    left = f.spare_cents - amount
    lead_en, lead_el = f"{purpose}, {eur(amount)}", f"{purpose}, {eur(amount, 'el')}"
    if verdict == "yes":
        h = ("Pay cash: you can afford it.", "Πληρώστε μετρητά: μπορείτε να το αντέξετε.")
        d = (
            f"{lead_en}: after the next 30 days' payments you'd still have {eur(left)} spare "
            "and your safety net stays whole. A loan would only add interest.",
            f"{lead_el}: μετά τις πληρωμές των επόμενων 30 ημερών θα σας έμεναν ακόμα "
            f"{eur(left, 'el')} και το αποθεματικό σας μένει ακέραιο. Ένα δάνειο θα πρόσθετε "
            "μόνο τόκους.",
        )
    elif verdict == "tight":
        h = (
            "Spread it: cash would eat into your safety net.",
            "Σε δόσεις: τα μετρητά θα έτρωγαν το αποθεματικό σας.",
        )
        d = (
            f"{lead_en}: you could pay cash, but only {eur(left)} would be left after the next "
            "30 days, with your safety net still short.",
            f"{lead_el}: θα μπορούσατε να πληρώσετε μετρητά, αλλά θα έμεναν μόνο "
            f"{eur(left, 'el')} μετά τις επόμενες 30 μέρες, με το αποθεματικό ακόμα λειψό.",
        )
    else:
        h = (
            "Don't pay cash: it's more than you have spare.",
            "Όχι μετρητά: είναι περισσότερα από όσα σας περισσεύουν.",
        )
        d = (
            f"{lead_en}: that's {eur(-left)} more than you have spare after the next 30 days.",
            f"{lead_el}: είναι {eur(-left, 'el')} περισσότερα από όσα σας περισσεύουν μετά τις "
            "επόμενες 30 μέρες.",
        )
    if verdict != "yes" and fixes:
        total = sum(x.cents for x in fixes)
        d = (
            d[0] + f" Free fixes first: {len(fixes)} savings worth {eur(total)} a year.",
            d[1] + f" Πρώτα οι δωρεάν κινήσεις: {len(fixes)} εξοικονομήσεις αξίας "
            f"{eur(total, 'el')} τον χρόνο.",
        )
    return Affordability(cash_verdict=verdict, recommend=recommend, headline_en=h[0],  # type: ignore[arg-type]
                         headline_el=h[1], detail_en=d[0], detail_el=d[1], cash_lowest_cents=left,
                         floor_cents=0, free_fixes=fixes)  # fmt: skip


def rent_cents(db: Session) -> int:
    """Average monthly rent (housing) over the last full months: a home loan replaces it."""
    from app.personal import engine as pe

    _, sc, state = _personal_state(db)
    spend = pe._spend_by_month(pe.transactions(sc, state))
    return pe._avg(spend, pe._months(sc), ("housing",))


def _shared(workspace: str, kind: str) -> Shared:
    base = SHARED[workspace]
    if kind not in ("mortgage", "car"):
        return base
    return base.model_copy(update={
        "en": base.en[:3] + ["Your savings for this goal: how much, how regularly, since when"]
        + base.en[3:],
        "el": base.el[:3] + ["Οι αποταμιεύσεις σας για τον στόχο: πόσα, πόσο τακτικά, από πότε"]
        + base.el[3:]})  # fmt: skip


async def make_quote(
    db: Session,
    bank: BankClient,
    jinius: JiniusClient,
    *,
    workspace: E.Workspace,
    purpose: str,
    amount_cents: int,
    merchant: str | None = None,
    offer_id: str | None = None,
    save: bool = True,
    kind: E.LoanKind = "general",
    goal_id: int | None = None,
) -> QuoteOut:
    """`save=False` (the assistant) works it out without storing or auditing anything.
    `kind` (personal only): "checkout" (3/6/12 instalments at a Jinius Marketplace checkout),
    "mortgage" or "car" (longer terms; the bank also sees the savings history of `goal_id`)."""
    if workspace == "business" and kind != "general":
        raise HTTPException(status_code=422, detail="This kind of loan is for the personal side")
    if workspace == "business":
        bf, _ = await business_facts(db, bank, jinius)
        today = bf.today
        aff = _affordability_business(bf, amount_cents, purpose)
        options = E.business_options(bf, amount_cents, today)
        fixes = bf.free_fixes

        def risk_at(a: int, term: int, apr: float) -> E.Risk:
            m = monthly_payment(a, apr, term)
            return E.business_risk(bf, a, m, E._biz_lowest(bf, today, a, m)[0])
    else:
        pf0 = personal_facts(db)
        pf = E.facts_for(pf0, kind, rent_cents(db))
        today = pf.today
        aff = _affordability_personal(pf0, amount_cents, purpose)
        options = (E.personal_options(pf, amount_cents, today) if kind == "general"
                   else E.kind_options(pf, kind, amount_cents, today))  # fmt: skip
        fixes = pf.free_fixes

        def risk_at(a: int, term: int, apr: float) -> E.Risk:
            return E.personal_risk(pf, a, monthly_payment(a, apr, term))

    longest = max(options, key=lambda o: o.term_months)
    options = [
        o.model_copy(update={"risk": E.add_improvements(
            o.risk, lambda a, o=o: risk_at(a, o.term_months, o.apr), amount_cents,
            longest if longest.term_months > o.term_months else None, fixes)})
        for o in options
    ]  # fmt: skip
    options = [E.with_summary(o, workspace) for o in options]
    best = E.recommended(options)
    if kind == "checkout":
        # The interest-free option the person can afford comes first.
        fits = [o for o in options if o.risk.grade not in E.NOT_FOR_INSTALMENTS]
        best = min(fits, key=lambda o: (o.total_interest_cents, -o.term_months)) if fits else best
    extra: dict[str, Any] = {"kind": kind, "goal_id": goal_id}
    if kind == "checkout":
        extra["checkout"] = E.checkout_verdict(pf, amount_cents, best, today)
    if kind != "general":
        extra["indicative_en"], extra["indicative_el"] = E.INDICATIVE
    row = LoanQuote(workspace=workspace, data={})
    if save:
        db.add(row)
        db.flush()
    out = QuoteOut(
        id=row.id or 0, workspace=workspace, purpose=purpose, amount_cents=amount_cents,
        merchant=merchant, offer_id=offer_id, today=today, affordability=aff, options=options,
        recommended_option_id=best.id, risk=best.risk, shared=_shared(workspace, kind), **extra,
    )  # fmt: skip
    if not save:
        return out
    row.data = out.model_dump(mode="json")
    audit.record(db, actor="user", action="loans.quote",
                 summary=f"Checked loan options for {purpose} ({eur(amount_cents)})",
                 summary_el=f"Έλεγχος επιλογών δανείου για {purpose} ({eur(amount_cents, 'el')})",
                 entity_type="loan_quote", entity_id=str(row.id),
                 details={"workspace": workspace, "amount_cents": amount_cents, "kind": kind,
                          "grade": best.risk.grade, "cash_verdict": aff.cash_verdict})  # fmt: skip
    db.commit()
    return out


# ---- Applications -------------------------------------------------------------------------
def _projection(quote: dict, option: dict, facts: E.BusinessFacts | E.PersonalFacts | None) -> dict:
    """What the bank sees: 12 months of free cash with the repayment, and (business) the 90-day
    path with and without the repayments, weekly."""
    monthly = int(option["monthly_cents"])
    term = int(option["term_months"])
    out: dict[str, Any] = {"months": []}
    if isinstance(facts, E.BusinessFacts):
        base = facts.monthly_left_cents - facts.existing_monthly_cents
        start = facts.today
        pays = [(add_months(start, n), monthly) for n in range(1, 13)]
        from app.routers.afford import with_purchase

        path = with_purchase(facts.balances, facts.today, pays)
        out["daily"] = [
            {"date": facts.dates[i].isoformat(), "without_cents": facts.balances[i],
             "with_cents": path[i]}
            for i in range(0, len(path), 7)
        ]  # fmt: skip
        out["monthly_left_cents"] = facts.monthly_left_cents
    elif isinstance(facts, E.PersonalFacts):
        base = facts.free_monthly_cents
        start = facts.today
        out["income_monthly_cents"] = facts.income_monthly_cents
    else:
        return out
    cum = 0
    for n in range(1, 13):
        pay = monthly if n <= term else 0
        net = base - pay
        cum += net
        out["months"].append({"month": add_months(start, n).strftime("%Y-%m"),
                              "free_cents": base, "repayment_cents": pay, "net_cents": net,
                              "cumulative_cents": cum})  # fmt: skip
    return out


async def apply(
    db: Session,
    bank: BankClient,
    jinius: JiniusClient,
    tasks: BackgroundTasks,
    *,
    workspace: E.Workspace,
    quote_id: int,
    option_id: str,
    lang: str = "en",
) -> PartnerItem:
    row = db.get(LoanQuote, quote_id)
    if row is None or row.workspace != workspace:
        raise HTTPException(status_code=404, detail="Quote not found")
    q = row.data
    option = next((o for o in q["options"] if o["id"] == option_id), None)
    if option is None:
        raise HTTPException(status_code=422, detail="Unknown option")
    risk = option["risk"]
    if risk["grade"] == "E":
        raise LocalizedError(
            422,
            "Pyxis won't send an application graded E: " + "; ".join(risk["improve_en"][:2]),
            "Η Pyxis δεν στέλνει αίτηση με βαθμό E: " + "; ".join(risk["improve_el"][:2]),
            "grade_e",
        )
    kind = q.get("kind") or "general"
    if kind == "checkout" and risk["grade"] in E.NOT_FOR_INSTALMENTS:
        raise LocalizedError(
            422,
            "Pyxis won't offer instalments you can't keep up: " + (
                (q.get("checkout") or {}).get("alternative_en") or ""),
            "Η Pyxis δεν προτείνει δόσεις που δεν θα σας βγαίνουν: " + (
                (q.get("checkout") or {}).get("alternative_el") or ""),
            "checkout_unaffordable",
        )  # fmt: skip
    if workspace == "business":
        from app.routers.profile import _current, _out

        facts: Any = (await business_facts(db, bank, jinius))[0]
        p = _out(_current(db))
        customer = {"type": "business", "name": p.name, "sector": p.sector, "city": p.city}
    else:
        facts = personal_facts(db)
        customer = {"type": "personal", "name": facts.name}  # name only: no ID numbers
        customer["income_monthly_cents"] = facts.income_monthly_cents
        customer["essentials_monthly_cents"] = facts.essentials_monthly_cents
        customer["existing_monthly_cents"] = facts.existing_monthly_cents
    now = datetime.now(UTC)
    data = {
        "quote_id": quote_id,
        "purpose": q["purpose"],
        "amount_cents": q["amount_cents"],
        "merchant": q.get("merchant"),
        "offer_id": q.get("offer_id"),
        "option": {k: v for k, v in option.items() if k != "risk"},
        "risk": risk,
        "affordability": q["affordability"],
        "customer": customer,
        "projection": _projection(q, option, facts),
        "consent": {"given": True, "at": now.isoformat(), "lang": lang,
                    "shared": q["shared"]["en"], "shared_el": q["shared"]["el"]},
        "today": q["today"],
        "lang": lang,
        "kind": kind,
        "goal_id": q.get("goal_id"),
    }  # fmt: skip
    if kind in ("mortgage", "car") and q.get("goal_id"):
        data["savings"] = goal_savings(db, int(q["goal_id"]))
    item = store.create_item(
        db, partner=PARTNER, kind=KIND, data=data, workspace=workspace, actor="user",
        summary=f"Sent a pre-approval application to Bank of Cyprus: {q['purpose']}, "
        f"{eur(q['amount_cents'])}, grade {risk['grade']}",
        summary_el=f"Αποστολή αίτησης προέγκρισης στην Τράπεζα Κύπρου: {q['purpose']}, "
        f"{eur(q['amount_cents'], 'el')}, βαθμός {risk['grade']}",
    )  # fmt: skip
    audit.record(db, actor="user", action="loans.consent",
                 summary="Consented to share the application pack with Bank of Cyprus",
                 summary_el="Συγκατάθεση για κοινοποίηση του φακέλου στην Τράπεζα Κύπρου",
                 entity_type="partner_item", entity_id=str(item.id),
                 details={"shared": q["shared"]["en"]})  # fmt: skip
    db.commit()
    webhooks.schedule(tasks, PARTNER, "application.submitted", {
        "id": item.id, "ref": item.ref, "workspace": workspace, "purpose": q["purpose"],
        "amount_cents": q["amount_cents"], "risk_grade": risk["grade"], "kind": kind})  # fmt: skip
    if kind == "checkout" and get_settings().demo_story:
        # Checkout pre-approval is instant: the mock bank's rules decide at once (grade A-C).
        _auto_decide(db, item)
        db.commit()
    return item


def goal_savings(db: Session, goal_id: int) -> dict[str, Any]:
    """The savings history the bank sees for a mortgage or car application (no statements)."""
    _, _, state = _personal_state(db)
    g = next((x for x in state.get("goals", []) if x["id"] == goal_id), None)
    if g is None:
        return {}
    so = g.get("standing_order") or {}
    big = g.get("big") or {}
    return {"goal": g["name"], "saved_cents": g["saved_cents"], "target_cents": g["target_cents"],
            "standing_order_monthly_cents": so.get("amount_cents"),
            "standing_order_since": so.get("start_date"), "price_cents": big.get("price_cents"),
            "deposit_pct": big.get("deposit_pct"), "created_on": big.get("created_on")}  # fmt: skip


def get_app(db: Session, app_id: int, workspace: str | None = None) -> PartnerItem:
    item = store.get_item(db, PARTNER, KIND, app_id)
    if workspace and item.workspace != workspace:
        raise HTTPException(status_code=404, detail="Not found")
    return item


def decide(
    db: Session,
    item: PartnerItem,
    *,
    decision: str,
    amount_cents: int,
    term_months: int,
    apr: float,
    conditions: list[str],
    expires_at: date,
    reason: str,
    actor: str,
    conditions_el: list[str] | None = None,
    reason_el: str | None = None,
    auto: bool = False,
) -> PartnerItem:
    if item.status not in (store.SUBMITTED, store.IN_REVIEW):
        raise HTTPException(status_code=409, detail=f"Application is already {item.status}")
    if decision == "declined":
        amount_cents = 0
    elif amount_cents <= 0:
        raise HTTPException(status_code=422, detail="An approval needs an amount")
    monthly = monthly_payment(amount_cents, apr, term_months) if amount_cents else 0
    d = {"decision": decision, "amount_cents": amount_cents, "term_months": term_months,
         "apr": apr, "monthly_cents": monthly, "conditions": conditions,
         "conditions_el": conditions_el if conditions_el is not None else conditions,
         "expires_at": expires_at.isoformat(), "reason": reason,
         "reason_el": reason_el if reason_el is not None else reason, "auto": auto}  # fmt: skip
    words = {"preapproved": ("pre-approved", "προεγκρίθηκε"),
             "conditional": ("approved with conditions", "εγκρίθηκε υπό όρους"),
             "declined": ("declined", "απορρίφθηκε")}[decision]  # fmt: skip
    store.set_status(db, item, store.DECIDED, actor=actor, decision=d,
                     summary=f"Bank of Cyprus {words[0]} {item.ref}"
                     + (f": {eur(amount_cents)}" if amount_cents else ""),
                     summary_el=f"Η αίτηση {item.ref} {words[1]} από την Τράπεζα Κύπρου"
                     + (f": {eur(amount_cents, 'el')}" if amount_cents else ""))  # fmt: skip
    return item


def settle_due(db: Session) -> int:
    """Demo data only: the mock bank decides applications still waiting after a few seconds."""
    n = 0
    for item in store.list_items(db, PARTNER, KIND, status=store.SUBMITTED):
        if not store.auto_decision_due(item):
            continue
        _auto_decide(db, item)
        n += 1
    if n:
        db.commit()
    return n


def _auto_decide(db: Session, item: PartnerItem) -> None:
    opt = item.data["option"]
    today = date.fromisoformat(item.data.get("today") or get_settings().today().isoformat())
    r = E.auto_decision(item.data["risk"]["grade"], int(item.data["amount_cents"]),
                        int(opt["term_months"]), float(opt["apr"]), today, item.workspace)  # fmt: skip
    decide(db, item, decision=r.decision, amount_cents=r.amount_cents,
           term_months=r.term_months, apr=r.apr, conditions=r.conditions,
           conditions_el=r.conditions_el, expires_at=r.expires_at, reason=r.reason,
           reason_el=r.reason_el, actor=f"partner:{PARTNER}", auto=True)  # fmt: skip


def _accepted(db: Session, workspace: str) -> list[PartnerItem]:
    return store.list_items(db, PARTNER, KIND, status=ACCEPTED, workspace=workspace)


def accept(db: Session, item: PartnerItem, tasks: BackgroundTasks) -> PartnerItem:
    d = item.decision or {}
    if item.status != store.DECIDED or d.get("decision") not in ("preapproved", "conditional"):
        raise HTTPException(status_code=409, detail="There is no offer to accept")
    today = date.fromisoformat(item.data.get("today"))
    if date.fromisoformat(d["expires_at"]) < today:
        raise HTTPException(status_code=409, detail="The offer has expired")
    amount, term, apr = int(d["amount_cents"]), int(d["term_months"]), float(d["apr"])
    purpose = item.data["purpose"]
    payout = today  # paid to the seller today; the first repayment a month later
    rows = schedule(amount, apr, term, payout)
    if item.workspace == "business":
        label = f"Bank of Cyprus loan ({item.ref})"
        db.add(
            PlanAdjustment(
                kind="loan",
                ref_id=item.ref,
                on_date=payout,
                amount_cents=amount,
                label=f"{label}: payout",
                source="loan",
                note=purpose,
            )
        )
        db.add(
            PlanAdjustment(
                kind="loan",
                ref_id=item.ref,
                on_date=payout,
                amount_cents=-amount,
                label=f"{purpose} (paid with the loan)",
                source="loan",
                note=purpose,
            )
        )
        for r in rows:
            db.add(PlanAdjustment(kind="loan", ref_id=item.ref, on_date=r.date,
                                  amount_cents=-r.payment_cents,
                                  label=f"{label}: repayment {r.n}/{term}", source="loan",
                                  note=purpose))  # fmt: skip
    else:
        row, _, state = _personal_state(db)
        loans = list(state.get("loans", []))
        checkout = item.data.get("kind") == "checkout"
        loans.append({"ref": item.ref,
                      "label": (f"Bank of Cyprus instalments: {purpose}" if checkout
                                else f"Bank of Cyprus loan: {purpose}"),
                      "label_el": (f"Δόσεις Τράπεζας Κύπρου: {purpose}" if checkout
                                   else f"Δάνειο Τράπεζας Κύπρου: {purpose}"),
                      "monthly_cents": rows[0].payment_cents, "first_date": rows[0].date.isoformat(),
                      "term_months": term, "amount_cents": amount})  # fmt: skip
        state["loans"] = loans
        row.data = state
        flag_modified(row, "data")
    store.set_status(db, item, ACCEPTED, actor="user",
                     summary=f"Accepted the Bank of Cyprus offer {item.ref}: {eur(amount)} over "
                     f"{term} months",
                     summary_el=f"Αποδοχή της προσφοράς {item.ref} της Τράπεζας Κύπρου: "
                     f"{eur(amount, 'el')} σε {term} μήνες")  # fmt: skip
    item.decision = {**d, "accepted_at": datetime.now(UTC).isoformat(),
                     "monthly_cents": rows[0].payment_cents, "payout_date": payout.isoformat()}  # fmt: skip
    flag_modified(item, "decision")
    db.commit()
    webhooks.schedule(tasks, PARTNER, "application.accepted",
                      {"id": item.id, "ref": item.ref, "amount_cents": amount})  # fmt: skip
    return item


# ---- Output -------------------------------------------------------------------------------
def status_words(item: PartnerItem) -> tuple[str, str]:
    d = item.decision or {}
    if item.status == ACCEPTED:
        return "Accepted: the loan is in your plan.", "Αποδεκτή: το δάνειο είναι στο πλάνο σας."
    if item.status == store.DECIDED:
        dec = d.get("decision")
        if dec == "preapproved":
            until = date.fromisoformat(d["expires_at"])
            return (f"Pre-approved: {eur(d['amount_cents'])} until {day(until)}.",
                    f"Προεγκρίθηκε: {eur(d['amount_cents'], 'el')} έως "
                    f"{day(until, 'el')}.")  # fmt: skip
        if dec == "conditional":
            return (
                f"Approved with conditions: {eur(d['amount_cents'])}.",
                f"Εγκρίθηκε υπό όρους: {eur(d['amount_cents'], 'el')}.",
            )
        return "Declined by Bank of Cyprus.", "Απορρίφθηκε από την Τράπεζα Κύπρου."
    if item.status == store.IN_REVIEW:
        return (
            "A Bank of Cyprus officer is reviewing it.",
            "Την εξετάζει υπάλληλος της Τράπεζας Κύπρου.",
        )
    return (
        "Sent to Bank of Cyprus: waiting for a decision.",
        "Στάλθηκε στην Τράπεζα Κύπρου: αναμένεται απόφαση.",
    )


def app_out(item: PartnerItem, *, partner: bool = False) -> dict[str, Any]:
    """The customer's view (and, with partner=True, the bank's full application)."""
    data = item.data
    en, el = status_words(item)
    out: dict[str, Any] = {
        "id": item.id,
        "ref": item.ref,
        "workspace": item.workspace,
        "status": item.status,
        "status_en": en,
        "status_el": el,
        "purpose": data["purpose"],
        "amount_cents": data["amount_cents"],
        "merchant": data.get("merchant"),
        "option": data["option"],
        "risk_grade": data["risk"]["grade"],
        "submitted_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
        "decision": item.decision or None,
        "can_accept": item.status == store.DECIDED
        and (item.decision or {}).get("decision") in ("preapproved", "conditional"),
        "shared_en": data["consent"]["shared"],
        "shared_el": data["consent"]["shared_el"],
        "kind": data.get("kind", "general"),
        "goal_id": data.get("goal_id"),
    }
    if partner:
        out |= {
            "pack_url": f"/partner/v1/boc/applications/{item.id}/pack.pdf",
            "customer": data["customer"],
            "consent": data["consent"],
            "risk": data["risk"],
            "affordability": data["affordability"],
            "projection": data["projection"],
            "lang": data.get("lang", "en"),
            "savings": data.get("savings"),
        }
    else:
        out |= {"pack_url": f"/loans/applications/{item.id}/pack.pdf", "risk": data["risk"]}
    return out


def decision_alerts(db: Session, today: date) -> list[dict]:
    """Alerts for decided applications waiting for the customer (business and personal)."""
    out = []
    for item in store.list_items(db, PARTNER, KIND, status=store.DECIDED):
        d = item.decision
        en, el = status_words(item)
        good = d.get("decision") != "declined"
        out.append({
            "id": f"loan-{item.id}-{d.get('decision')}",
            "kind": "loan",
            "severity": "warning" if good else "info",
            "title": f"Bank of Cyprus answered: {item.data['purpose']}",
            "title_el": f"Απάντηση Τράπεζας Κύπρου: {item.data['purpose']}",
            "body": en + (" Review and accept it in Pyxis." if good else ""),
            "body_el": el + (" Δείτε την και αποδεχτείτε τη στην Pyxis." if good else ""),
            "date": today,
            "amount_cents": d.get("amount_cents") or None,
            "href": ("/personal/loans" if item.workspace == "personal" else "/loans")
            + f"?application={item.id}",
            "link_label": "See the offer" if good else "See why",
            "link_label_el": "Δείτε την προσφορά" if good else "Δείτε γιατί",
        })  # fmt: skip
    return out

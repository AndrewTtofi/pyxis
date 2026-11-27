"""Assistant answers for the personal-side features, in both engines:

- "Give my staff Pyxis" / «δώσε την Pyxis στο προσωπικό» (business): `staff_invite_status`.
- "Can I pay for this in instalments?" / «μπορώ να το πάρω σε δόσεις;» (personal):
  `checkout_quote`, the Jinius Marketplace item with Bank of Cyprus instalments (3/6/12), only
  when they fit (grade A-C), otherwise cash later or a smaller item.
- "When can I buy a house?" / «πότε μπορώ να πάρω σπίτι;», "save for a car" (personal):
  `goal_readiness`, the deposit, the monthly saving and the readiness date.

Read only: nothing is saved or shared by asking. The buttons call audited endpoints the user
confirms (allow-listed in web/components/assistant/assistant-panel.tsx) or open the page.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from app.assistant.intents import Intent, _has, normalise, parse_amount
from app.assistant.tools import Ctx, ToolResult, call, item, list_card, metric, nav

# ---- Intents (checked before the generic ones in intents.detect) ---------------------------
STAFF = (r"\b(give|offer|invite)\b.*\b(staff|employees|team|workers)\b|"
         r"\b(staff|employees)\b.*\b(pyxis|salary accounts?|bank of cyprus accounts?)\b|"
         r"\bπροσωπικ\w*\b.*\b(pyxis|λογαριασμ)|\b(δωσε|δωστε|προσκαλεσε|προσκαλεστε)\b.*"
         r"\b(προσωπικ|υπαλληλ|εργαζομεν|συνεργατ)")  # fmt: skip
CHECKOUT = (r"\binstal?ments?\b|\bpay (for )?(it|this|that) (monthly|over time)\b|"
            r"\bpay later\b|\bσε δοσεισ\b|\bμε δοσεισ\b|\bδοσεισ\b")  # fmt: skip
HOME = r"\b(house|home|flat|apartment|mortgage)\b|\bσπιτι|\bδιαμερισμα|\bστεγαστικ|\bκατοικια"
CAR = r"\bcar\b|\bαυτοκινητ|\bαμαξι"
GOAL_VERB = (r"\bwhen\b|\bsave\b|\bsaving\b|\bdeposit\b|\bready\b|\bpre-?approv|\bbuy\b|"
             r"\bποτε\b|\bμαζεψ|\bαποταμιευ|\bπροκαταβολ|\bετοιμ|\bπαρω\b|\bαγορασω\b|"
             r"\bαποκτησω\b")  # fmt: skip


GOAL_SAVE = r"\bsave\b|\bsaving\b|\bput aside\b|\bμαζεψ|\bαποταμιευ|\bβαλω στην ακρη"


def detect(text: str, workspace: str) -> Intent | None:
    """One of the three intents, or None (the generic detector carries on)."""
    if workspace == "business":
        return Intent("staff_pyxis") if _has(STAFF, text) else None
    if _has(CHECKOUT, text) and not _has(r"\bsplit\b|\bχωρισ|\bafford\b|\bαντεξω", text):
        return Intent("checkout", {"query": text, "amount_cents": parse_amount(text)})
    home = _has(HOME, text)
    if parse_amount(text) and _has(GOAL_SAVE, text):
        return None  # "Save €2,000 for a car by June": an ordinary goal (p_goal_create)
    if (home or _has(CAR, text)) and _has(GOAL_VERB, text) and not _has(r"\bafford\b", text):
        if home and _has(r"\b(rent|ενοικι)", text) and not _has(r"\bbuy|αγορασ|παρω", text):
            return None
        return Intent("big_goal", {"template": "home" if home else "car",
                                   "price_cents": parse_amount(text)})  # fmt: skip
    return None


def _answer(intent: str, reply: str, r: ToolResult | None = None, chips: list[str] | None = None):
    from app.assistant.rules_engine import Answer  # lazy: rules_engine imports this module

    return Answer(intent, reply, r.cards if r else [], r.actions if r else [], chips or [])


# ---- Tools (shared by both engines) --------------------------------------------------------
def staff_invite_status(ctx: Ctx) -> ToolResult:
    from app.staff import service

    ov = service.overview(ctx.db)
    c, pkg, ben = ov["counts"], ov["package"], ov["owner_benefit"]
    words = {"not_invited": ("not invited yet", "δεν έχει προσκληθεί"),
             "invited": ("invited", "προσκλήθηκε"), "joined": ("joined", "μπήκε"),
             "account_opened": ("opened a Bank of Cyprus account", "άνοιξε λογαριασμό")}  # fmt: skip
    data = {
        "staff": c["total"], "invited": c["invited"], "joined": c["joined"],
        "accounts_opened": c["accounts_opened"], "bank_with_boc": c["at_boc"],
        "payroll_paid_through_boc": ov["payroll_paid"],
        "employee_package": [ctx.t(i["en"], i["el"]) for i in pkg["items"]],
        "owner_benefit": ben["lines_el" if ctx.lang == "el" else "lines_en"],
        "fees_waived": ben["fees_waived"], "figures": ctx.t(pkg["label_en"], pkg["label_el"]),
        "shared": ov["shared_el" if ctx.lang == "el" else "shared_en"],
        "not_shared": ctx.t(ov["not_shared_en"], ov["not_shared_el"]),
    }  # fmt: skip
    cards = [list_card(ctx.t("Your staff and Pyxis", "Το προσωπικό σας και η Pyxis"), [
        item(p["name"], ctx.t(*words[p["status"]])) for p in ov["people"]])]  # fmt: skip
    label = (ctx.t("Invite my staff", "Πρόσκληση προσωπικού") if c["invited"] < c["total"]
             else ctx.t("See my staff", "Το προσωπικό μου"))  # fmt: skip
    return ToolResult(data, cards, [nav(label, "/staff")])


async def checkout_quote(ctx: Ctx, query: str = "", listing_id: str | None = None,
                         amount_cents: int | None = None) -> ToolResult:  # fmt: skip
    from app.loans import service as loans
    from app.opportunities import marketplace

    x = marketplace.find_listing(listing_id) if listing_id else None
    if x is None and query:
        found = marketplace.search(query)["items"]
        if amount_cents:
            found = [f for f in found if f["total_cents"] <= amount_cents] or found
        x = found[0] if found else None
    if x is not None:
        x = marketplace.listing_out(x)
        title, amount = ctx.t(x["title"], x["title_el"]), int(x["total_cents"])
    elif amount_cents:
        title, amount = ctx.t("Purchase", "Αγορά"), int(amount_cents)
    else:
        return ToolResult({"found": False}, [], [])
    q = await loans.make_quote(ctx.db, ctx.bank, ctx.jinius, workspace="personal",
                               purpose=title, amount_cents=amount, kind="checkout",
                               offer_id=x["id"] if x else None, save=False)  # fmt: skip
    co = q.checkout or {}
    best = next(o for o in q.options if o.id == q.recommended_option_id)
    data = {
        "found": True, "item": title, "merchant": x["merchant"] if x else None,
        "total_cents": amount, "available": co.get("available"), "grade": co.get("grade"),
        "grade_sentence": ctx.t(co.get("sentence_en", ""), co.get("sentence_el", "")),
        "options": [{"instalments": o.term_months, "monthly_cents": o.monthly_cents,
                     "apr": o.apr, "grade": o.risk.grade} for o in q.options],
        "recommended": {"instalments": best.term_months, "monthly_cents": best.monthly_cents,
                        "apr": best.apr},
        "merchant_paid": ctx.t(co.get("merchant_paid_en", ""), co.get("merchant_paid_el", "")),
        "alternative": ctx.t(co.get("alternative_en", ""), co.get("alternative_el", "")),
    }  # fmt: skip
    cards = [metric(ctx.t(f"{title}: {best.term_months} instalments a month",
                          f"{title}: {best.term_months} δόσεις τον μήνα"),
                    best.monthly_cents, tone="good" if co.get("available") else "warn")]  # fmt: skip
    if co.get("available"):
        cards.append(list_card(ctx.t("Pay with Bank of Cyprus", "Πληρωμή με Τράπεζα Κύπρου"), [
            item(ctx.t(f"{o.term_months} instalments", f"{o.term_months} δόσεις"),
                 ctx.t("interest-free", "άτοκα") if o.apr == 0 else
                 ctx.t(f"grade {o.risk.grade}", f"βαθμός {o.risk.grade}"), o.monthly_cents)
            for o in q.options]))  # fmt: skip
    href = "/personal/offers?" + urlencode({"q": x["category"] if x else title,
                                            "checkout": x["id"] if x else ""})  # fmt: skip
    actions = [nav(ctx.t("Pay in instalments", "Πληρωμή σε δόσεις") if co.get("available")
                   else ctx.t("See the options", "Δείτε τις επιλογές"), href)]  # fmt: skip
    return ToolResult(data, cards, actions)


def goal_readiness(ctx: Ctx, template: str = "home", price_cents: int | None = None,
                   place: str = "") -> ToolResult:  # fmt: skip
    from app.personal import big_goals as B
    from app.routers.big_goals import big_list

    d = big_list(ctx.db)
    goal = next((g for g in d["goals"] if g["big"]["template"] == template), None)
    tpl = B.TEMPLATES[template]
    if goal and not price_cents:
        r = goal["readiness"]
        data = {"has_goal": True, "goal": ctx.t(goal["name"], goal["name_el"]),
                "price_cents": goal["big"]["price_cents"], "deposit_cents": goal["target_cents"],
                "saved_cents": goal["saved_cents"], "monthly_cents": r["pace_cents"],
                "standing_order": bool(goal.get("standing_order")), "score": r["score"],
                "ready": r["ready"], "grade": r["grade"], "months_to_ready": r["months_to_ready"],
                "ready_date": r["ready_date"], "sentence": ctx.t(r["sentence_en"], r["sentence_el"]),
                "loan": r["loan"], "rules": ctx.t(B.RULES[0], B.RULES[1])}  # fmt: skip
        actions = [nav(ctx.t("Open my plan", "Το πλάνο μου"), f"/personal/goals?goal={goal['id']}")]
        if not goal.get("standing_order"):
            actions.insert(0, call(
                ctx.t(f"Save {ctx.eur(r['pace_cents'])} every month",
                      f"{ctx.eur(r['pace_cents'])} κάθε μήνα"),
                f"/personal/goals/{goal['id']}/standing-order",
                ctx.t("Standing order set up", "Η πάγια εντολή δημιουργήθηκε"),
                body={"amount_cents": r["pace_cents"], "frequency": "MONTHLY"}))  # fmt: skip
        cards = [metric(ctx.t(f"Readiness {r['score']}/100", f"Ετοιμότητα {r['score']}/100"),
                        goal["saved_cents"], tone="good" if r["ready"] else None)]  # fmt: skip
        return ToolResult(data, cards, actions)
    price = price_cents or tpl["price_cents"]
    p = B.plan(price, tpl, d["capacity_cents"], d["today"], d.get("start_cents", 0))
    place = place or tpl["place"]
    data = {"has_goal": False, "template": template, "price_cents": price,
            "deposit_cents": p["deposit_cents"], "deposit_pct": tpl["deposit_pct"],
            "loan_cents": p["loan_cents"], "monthly_cents": p["monthly_cents"],
            "months": p["months"], "ready_by": p["ready_by"], "start_cents": p["start_cents"],
            "rules": ctx.t(B.RULES[0], B.RULES[1])}  # fmt: skip
    cards = [list_card(ctx.t(tpl["name_en"], tpl["name_el"]), [
        item(ctx.t("Price", "Τιμή"), None, price),
        item(ctx.t(f"Deposit ({tpl['deposit_pct']}%, indicative)",
                   f"Προκαταβολή ({tpl['deposit_pct']}%, ενδεικτικά)"), None, p["deposit_cents"]),
        item(ctx.t("A month, by standing order", "Τον μήνα, με πάγια εντολή"), None,
             p["monthly_cents"]),
    ] + ([item(ctx.t("Head start from idle cash", "Αρχή από αδρανή μετρητά"), None,
               p["start_cents"])] if p["start_cents"] else []))]  # fmt: skip
    body: dict[str, Any] = {
        "template": template,
        "price_cents": price,
        "place": place,
        "start_cents": p["start_cents"],
    }
    actions = [
        call(ctx.t("Yes, set this goal", "Ναι, βάλτε τον στόχο"), "/personal/goals/big",
             ctx.t("Goal set", "Ο στόχος μπήκε"), body=body),
        nav(ctx.t("Change the price", "Αλλαγή τιμής"), f"/personal/goals?template={template}"),
    ]  # fmt: skip
    return ToolResult(data, cards, actions)


# ---- Rules-engine handlers ------------------------------------------------------------------
async def staff_pyxis(ctx: Ctx, it: Intent):
    r = staff_invite_status(ctx)
    d = r.data
    lead = ctx.t(
        f"Your {d['staff']} staff are paid through Bank of Cyprus. You can give each of them Pyxis "
        f"for free, with a free salary account: {'; '.join(x.lower() for x in d['employee_package'])} "
        f"({d['figures'][:-1].lower()}).",
        f"Οι {d['staff']} συνεργάτες σας πληρώνονται μέσω της Τράπεζας Κύπρου. Μπορείτε να δώσετε "
        f"στον καθένα δωρεάν την Pyxis, με δωρεάν λογαριασμό μισθοδοσίας: "
        f"{'· '.join(x[0].lower() + x[1:] for x in d['employee_package'])} (ενδεικτικά).")  # fmt: skip
    status = ctx.t(
        f"So far: {d['invited']} invited, {d['joined']} joined, {d['bank_with_boc']} of "
        f"{d['staff']} bank with Bank of Cyprus.",
        f"Μέχρι τώρα: {d['invited']} προσκλήσεις, {d['joined']} μπήκαν, {d['bank_with_boc']} από "
        f"{d['staff']} έχουν λογαριασμό στην Τράπεζα Κύπρου.")  # fmt: skip
    privacy = ctx.t("You share only names and a phone or email, never salaries.",
                    "Δίνετε μόνο ονόματα και τηλέφωνο ή email, ποτέ μισθούς.")  # fmt: skip
    return _answer("staff_pyxis", " ".join([lead, status, privacy]), r)


async def checkout(ctx: Ctx, it: Intent):
    r = await checkout_quote(ctx, it.slots.get("query", ""), None, it.slots.get("amount_cents"))
    d = r.data
    if not d.get("found"):
        return _answer("checkout", ctx.t(
            'Which item? For example: "Can I pay for a laptop in instalments?"',
            "Ποιο προϊόν; Για παράδειγμα: «Μπορώ να πάρω laptop σε δόσεις;»"))  # fmt: skip
    rec = d["recommended"]
    if d["available"]:
        reply = ctx.t(
            f"Yes. {d['item']} ({ctx.eur(d['total_cents'])}): spread it over "
            f"{rec['instalments']} months for {ctx.eur(rec['monthly_cents'])} a month with Bank of "
            f"Cyprus. {d['grade_sentence']} {d['merchant_paid']}",
            f"Ναι. {d['item']} ({ctx.eur(d['total_cents'])}): σε {rec['instalments']} δόσεις των "
            f"{ctx.eur(rec['monthly_cents'])} τον μήνα με την Τράπεζα Κύπρου. "
            f"{d['grade_sentence']} {d['merchant_paid']}")  # fmt: skip
    else:
        reply = ctx.t(f"Not in instalments right now. {d['grade_sentence']} {d['alternative']}",
                      f"Όχι σε δόσεις αυτή τη στιγμή. {d['grade_sentence']} {d['alternative']}")  # fmt: skip
    return _answer("checkout", reply, r)


async def big_goal(ctx: Ctx, it: Intent):
    r = goal_readiness(ctx, it.slots.get("template", "home"), it.slots.get("price_cents"))
    d = r.data
    if d["has_goal"]:
        reply = d["sentence"] + " " + ctx.t(
            f"Saved {ctx.eur(d['saved_cents'])} of {ctx.eur(d['deposit_cents'])}, "
            f"{ctx.eur(d['monthly_cents'])} a month.",
            f"Μαζέψατε {ctx.eur(d['saved_cents'])} από {ctx.eur(d['deposit_cents'])}, "
            f"{ctx.eur(d['monthly_cents'])} τον μήνα.")  # fmt: skip
        return _answer("big_goal", reply, r)
    from app.personal.big_goals import MONTHS_EL_ACC, month_year

    when = d["ready_by"]
    home = d["template"] == "home"
    reply = ctx.t(
        f"A {ctx.eur(d['price_cents'])} {'home' if home else 'car'} needs a deposit of "
        f"{ctx.eur(d['deposit_cents'])} ({d['deposit_pct']}%, indicative). Saving "
        f"{ctx.eur(d['monthly_cents'])} a month by Bank of Cyprus standing order gets you there by "
        f"{month_year(when, 'en')}; then Bank of Cyprus can lend the rest "
        f"({ctx.eur(d['loan_cents'])}).",
        f"{'Ένα σπίτι' if home else 'Ένα αυτοκίνητο'} {ctx.eur(d['price_cents'])} θέλει "
        f"προκαταβολή {ctx.eur(d['deposit_cents'])} ({d['deposit_pct']}%, ενδεικτικά). Με "
        f"{ctx.eur(d['monthly_cents'])} τον μήνα με πάγια εντολή στην Τράπεζα Κύπρου φτάνετε ως "
        f"τον {MONTHS_EL_ACC[when.month - 1]} {when.year}· μετά η Τράπεζα Κύπρου μπορεί να "
        f"δανείσει τα υπόλοιπα ({ctx.eur(d['loan_cents'])}).")  # fmt: skip
    return _answer("big_goal", reply, r)


HANDLERS = {"staff_pyxis": staff_pyxis, "checkout": checkout, "big_goal": big_goal}


# ---- Claude engine tools ------------------------------------------------------------------
CLAUDE_SPECS: list[dict[str, Any]] = [
    {
        "name": "staff_invite_status",
        "description": (
            "Business: the owner's staff (paid as one Bank of Cyprus payroll) and the free "
            "personal Pyxis offer for them: how many are invited, joined and bank with Bank of "
            "Cyprus, the free salary-account package (illustrative figures) and the owner's "
            "benefit. Recommend it after payroll questions. Only names and a phone or email are "
            "shared, never salaries. The button opens the invite page."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "checkout_quote",
        "description": (
            "Personal: pay for a Jinius Marketplace item in 3, 6 or 12 Bank of Cyprus "
            "instalments. Returns the monthly amounts, the cash-flow grade in one sentence, and "
            "whether instalments are offered (only grade A-C; otherwise cash later or a smaller "
            "item). The shop is paid in full upfront by Bank of Cyprus. Nothing is saved."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "What to buy, e.g. 'laptop'."},
                "amount_cents": {"type": "integer", "description": "Budget in euro cents."},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "goal_readiness",
        "description": (
            "Personal: a home or a car. With an existing goal: readiness score, the date the "
            "person is ready for a Bank of Cyprus mortgage or car-loan pre-approval, progress. "
            "Without one: the deposit (20%, indicative), the monthly saving by standing order and "
            "the date, with a button to set the goal. Recommend it when savings or big purchases "
            "come up."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "template": {"type": "string", "enum": ["home", "car"]},
                "price_cents": {"type": "integer", "description": "Price in euro cents."},
            },
            "required": ["template"],
            "additionalProperties": False,
        },
    },
]
CLAUDE_INTENT = {"staff_invite_status": "staff_pyxis", "checkout_quote": "checkout",
                 "goal_readiness": "big_goal"}  # fmt: skip
CLAUDE_BUSINESS = {"staff_invite_status"}
CLAUDE_PERSONAL = {"checkout_quote", "goal_readiness"}
PROMPT_NOTE = (
    "- Personal side, proactively when it fits and only with tool numbers: after payroll, offer "
    "free Pyxis for the staff (staff_invite_status); for a purchase, Bank of Cyprus instalments "
    "on Jinius (checkout_quote, never when it says not available); for savings, homes or cars, "
    "the readiness for a mortgage or car-loan pre-approval (goal_readiness).\n"
)


async def run_claude_tool(ctx: Ctx, name: str, args: dict) -> ToolResult:
    if name == "staff_invite_status":
        return staff_invite_status(ctx)
    if name == "checkout_quote":
        amount = args.get("amount_cents")
        amount = int(amount) if amount else None
        if amount is not None and not 0 < amount <= 50_000_000:
            raise ValueError("amount out of range")
        return await checkout_quote(ctx, normalise(str(args.get("query", ""))[:120]), None, amount)
    template = args.get("template")
    if template not in ("home", "car"):
        raise ValueError("template must be home or car")
    price = args.get("price_cents")
    price = int(price) if price else None
    if price is not None and not 100_000 <= price <= 500_000_000:
        raise ValueError("price out of range")
    return goal_readiness(ctx, template, price)

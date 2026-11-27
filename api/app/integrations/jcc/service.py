"""Pyxis's side of JCC payments: pay links for invoices, the counter QR, the payment callback.

Flow (both gateway modes):
1. The Collections agent asks for a pay link: `ensure_invoice_order` registers an order
   (register.do) once per open invoice and stores it as a `JccOrder` (status "registered").
2. The customer pays on the payment page (JCC's, or Pyxis's mock test page).
3. JCC calls the callback (`GET /jcc/callback?mdOrder=...`). Pyxis never trusts the callback's
   parameters: `process_callback` re-reads the order with getOrderStatusExtended.do and only then
   marks it paid, audit-logged as `actor=customer, action=jcc.paid`.
4. A paid invoice order turns the invoice into "paid" for every page (`with_jcc_payments` wraps the
   Jinius client) and its money joins today's balance in the forecast (`received_cents`), until
   the bank statement shows the settlement. Before any payment nothing changes at all.
"""

from __future__ import annotations

import io
import uuid
from datetime import date, timedelta
from typing import cast

import segno
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app import audit
from app.agents.text import day, eur
from app.config import Settings, get_settings
from app.integrations.jcc.base import JccError, JccGateway, OrderStatus, OrderStatusResponse
from app.integrations.jcc.mock import MockJccGateway, load_state
from app.integrations.jcc.test_gateway import JccTestGateway
from app.integrations.jinius.base import Bill, Invoice, InvoiceStatus, JiniusClient, Sale
from app.models import BusinessProfile, JccOrder

# Largest counter payment the test page accepts (EUR 10,000)
MAX_COUNTER_CENTS = 1_000_000
ALERT_DAYS = 7
METHOD_LABELS = {
    "card": ("card", "κάρτα"),
    "apple_pay": ("Apple Pay", "Apple Pay"),
    "google_pay": ("Google Pay", "Google Pay"),
}


# ---- Gateway ----------------------------------------------------------------------------
def build_gateway(settings: Settings, db: Session) -> JccGateway:
    if settings.jcc_mode == "test":
        return JccTestGateway(
            base_url=settings.jcc_test_base_url,
            username=settings.jcc_username,
            password=settings.jcc_password,
        )
    return MockJccGateway(db, pay_base_url=settings.public_web_url)


def callback_url(settings: Settings) -> str:
    return f"{settings.public_api_url.rstrip('/')}/jcc/callback"


def return_url(settings: Settings, order_number: str) -> str:
    """Where JCC's own page sends the customer afterwards (test mode)."""
    return f"{settings.public_web_url.rstrip('/')}/pay/done?order={order_number}"


def merchant_name(db: Session) -> str:
    row = db.scalars(select(BusinessProfile).order_by(BusinessProfile.id).limit(1)).first()
    if row is not None and row.name.strip():
        return row.name.strip()
    return "Maria's Bakery" if get_settings().demo_story else "Your business"


# ---- Orders ------------------------------------------------------------------------------
def order_by_id(db: Session, order_id: str) -> JccOrder | None:
    return db.scalars(select(JccOrder).where(JccOrder.order_id == order_id)).first()


def _next_number(db: Session, base: str) -> str:
    """A merchant-unique orderNumber: the invoice number, or `<number>-2` after a declined try."""
    taken = set(
        db.scalars(select(JccOrder.order_number).where(JccOrder.order_number.like(f"{base}%")))
    )
    if base not in taken:
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"


async def ensure_invoice_order(
    db: Session, gw: JccGateway, inv: Invoice, language: str = "en"
) -> JccOrder:
    """The open pay link for this invoice, registering one with the gateway if there is none."""
    current = db.scalars(
        select(JccOrder)
        .where(JccOrder.invoice_id == inv.invoice_id, JccOrder.status.in_(("registered", "paid")))
        .order_by(JccOrder.id.desc())
    ).first()
    if current is not None and current.amount_cents == inv.amount_cents:
        return current
    settings = get_settings()
    number = _next_number(db, inv.number)
    res = await gw.register(
        order_number=number,
        amount_cents=inv.amount_cents,
        return_url=return_url(settings, number),
        description=f"Invoice {inv.number}",
        language=language,
        dynamic_callback_url=callback_url(settings),
    )
    row = JccOrder(
        order_id=res.orderId,
        order_number=number,
        kind="invoice",
        invoice_id=inv.invoice_id,
        invoice_number=inv.number,
        customer=inv.customer_name,
        amount_cents=inv.amount_cents,
        currency="EUR",
        language=language,
        form_url=res.formUrl,
        status="registered",
        refunded_cents=0,
    )
    db.add(row)
    db.flush()
    return row


async def pay_links(
    db: Session, gw: JccGateway, invoices: list[tuple[Invoice, str]]
) -> dict[str, str]:
    """invoice_id -> pay link for each (invoice, language). A gateway failure leaves that invoice
    out (the reminder then falls back to the invoice page link) rather than failing the agents."""
    links: dict[str, str] = {}
    for inv, lang in invoices:
        try:
            links[inv.invoice_id] = (await ensure_invoice_order(db, gw, inv, lang)).form_url
        except JccError:
            continue
    return links


async def register_counter_order(
    db: Session, gw: JccGateway, amount_cents: int, language: str = "en"
) -> JccOrder:
    """A walk-in or catering payment through the permanent counter QR (any amount)."""
    if not 0 < amount_cents <= MAX_COUNTER_CENTS:
        raise JccError("4", "Amount is invalid")
    settings = get_settings()
    count = db.scalar(select(func.count()).select_from(JccOrder).where(JccOrder.kind == "counter"))
    number = _next_number(db, f"QR-{(count or 0) + 1:04d}")
    res = await gw.register(
        order_number=number,
        amount_cents=amount_cents,
        return_url=return_url(settings, number),
        description="Counter payment",
        language=language,
        dynamic_callback_url=callback_url(settings),
    )
    row = JccOrder(
        order_id=res.orderId,
        order_number=number,
        kind="counter",
        customer="",
        amount_cents=amount_cents,
        currency="EUR",
        language=language,
        form_url=res.formUrl,
        status="registered",
        refunded_cents=0,
    )
    db.add(row)
    db.flush()
    return row


STATUS_NAMES = {
    OrderStatus.REGISTERED: "registered",
    OrderStatus.PRE_AUTHORISED: "registered",
    OrderStatus.ACS_INITIATED: "registered",
    OrderStatus.DEPOSITED: "paid",
    OrderStatus.REVERSED: "reversed",
    OrderStatus.REFUNDED: "refunded",
    OrderStatus.DECLINED: "declined",
}


def _what(o: JccOrder) -> tuple[str, str]:
    if o.kind == "invoice":
        return (
            f"{o.customer} paid invoice {o.invoice_number}",
            f"Ο πελάτης {o.customer} εξόφλησε το τιμολόγιο {o.invoice_number}",
        )
    return (f"Counter payment {o.order_number}", f"Πληρωμή στο ταμείο {o.order_number}")


async def process_callback(db: Session, gw: JccGateway, order_id: str) -> JccOrder | None:
    """JCC's payment notification: re-check the order with the gateway, then record the change.

    Idempotent: a repeated callback for an order already marked paid writes nothing.
    """
    order = order_by_id(db, order_id)
    if order is None:
        return None
    st: OrderStatusResponse = await gw.status(order_id)
    if st.orderStatus is None:
        return order
    new = STATUS_NAMES.get(OrderStatus(st.orderStatus), order.status)
    refunded = st.paymentAmountInfo.refundedAmount
    if new == order.status and refunded == order.refunded_cents:
        return order
    old = order.status
    order.status = new
    order.refunded_cents = refunded
    if new == "paid" and old != "paid":
        if st.paymentAmountInfo.depositedAmount != order.amount_cents:
            # Never book more (or less) than was asked for: leave it for a human to check.
            order.status = old
            return order
        order.method = st.paymentWay or "card"
        order.paid_on = get_settings().today()
        en, el = _what(order)
        m_en, m_el = METHOD_LABELS.get(order.method, METHOD_LABELS["card"])
        audit.record(
            db,
            actor="customer",
            action="jcc.paid",
            entity_type="invoice" if order.kind == "invoice" else "jcc_order",
            entity_id=order.invoice_id or order.order_id,
            summary=f"{en} by {m_en}: {eur(order.amount_cents)} (JCC {gw.mode})",
            summary_el=f"{el} με {m_el}: {eur(order.amount_cents, 'el')} (JCC {gw.mode})",
            details={
                "order_id": order.order_id,
                "order_number": order.order_number,
                "amount_cents": order.amount_cents,
                "method": order.method,
                "gateway": gw.mode,
                "pan": st.cardAuthInfo.pan if st.cardAuthInfo else None,
            },
        )
    elif new == "declined":
        audit.record(
            db,
            actor="customer",
            action="jcc.declined",
            entity_type="invoice" if order.kind == "invoice" else "jcc_order",
            entity_id=order.invoice_id or order.order_id,
            summary=f"Card payment declined for {order.order_number} ({st.actionCodeDescription})",
            summary_el=f"Η πληρωμή με κάρτα απορρίφθηκε για {order.order_number}",
            details={"order_id": order.order_id, "action_code": st.actionCode},
        )
    db.flush()
    return order


async def refund(db: Session, gw: JccGateway, order: JccOrder) -> JccOrder:
    """Refund what is left of a paid order (owner's action)."""
    left = order.amount_cents - order.refunded_cents
    if order.status != "paid" or left <= 0:
        raise JccError("7", "Payment must be in a correct state")
    await gw.refund(order.order_id, left)
    st = await gw.status(order.order_id)
    order.refunded_cents = st.paymentAmountInfo.refundedAmount
    if order.refunded_cents >= order.amount_cents:
        order.status = "refunded"
    audit.record(
        db,
        actor="user",
        action="jcc.refunded",
        entity_type="invoice" if order.kind == "invoice" else "jcc_order",
        entity_id=order.invoice_id or order.order_id,
        summary=f"Refunded {eur(left)} for {order.order_number}",
        summary_el=f"Επιστροφή {eur(left, 'el')} για {order.order_number}",
        details={"order_id": order.order_id, "amount_cents": left, "gateway": gw.mode},
    )
    db.flush()
    return order


# ---- Effect on the books -------------------------------------------------------------------
def paid_orders(db: Session) -> list[JccOrder]:
    return list(
        db.scalars(
            select(JccOrder)
            .where(JccOrder.status.in_(("paid", "refunded")))
            .order_by(JccOrder.id.asc())
        )
    )


class JccSettledJinius:
    """Jinius with the invoices customers paid by JCC marked paid, plus the cash received.

    Only used when at least one JCC payment exists, so the demo numbers are untouched until
    someone actually pays. A proxy rather than a subclass: everything else (tenders, shops...)
    goes straight to the wrapped client.
    """

    def __init__(self, inner: JiniusClient, paid: dict[str, date], received: int) -> None:
        self.inner = inner
        self.paid = paid
        self.received_cents = received

    def _mark(self, inv: Invoice) -> Invoice:
        on = self.paid.get(inv.invoice_id)
        if on is None or inv.status not in (InvoiceStatus.OPEN, InvoiceStatus.OVERDUE):
            return inv
        return inv.model_copy(update={"status": InvoiceStatus.PAID, "paid_date": on})

    async def list_invoices(self, status: InvoiceStatus | None = None) -> list[Invoice]:
        marked = [self._mark(i) for i in await self.inner.list_invoices()]
        return [i for i in marked if status is None or i.status == status]

    async def get_invoice(self, invoice_id: str) -> Invoice:
        return self._mark(await self.inner.get_invoice(invoice_id))

    async def list_sales(self, start: date, end: date) -> list[Sale]:
        return await self.inner.list_sales(start, end)

    async def list_bills(self) -> list[Bill]:
        return await self.inner.list_bills()

    def __getattr__(self, name: str):
        return getattr(self.inner, name)


def with_jcc_payments(db: Session, jinius: JiniusClient) -> JiniusClient:
    orders = paid_orders(db)
    if not orders:
        return jinius
    paid = {
        o.invoice_id: o.paid_on or get_settings().today()
        for o in orders
        if o.kind == "invoice" and o.invoice_id and o.status == "paid"
    }
    received = sum(o.amount_cents - o.refunded_cents for o in orders)
    return cast(JiniusClient, JccSettledJinius(jinius, paid, received))


def received_cents(jinius: JiniusClient) -> int:
    """Card payments received through JCC that the bank statement doesn't show yet."""
    return (
        int(getattr(jinius, "received_cents", 0) or 0)
        if isinstance(jinius, JccSettledJinius)
        else 0
    )


# ---- Counter QR -----------------------------------------------------------------------------
def counter_link_id(db: Session) -> str:
    """The permanent counter link's id, created once (like JCC's permanent payment link)."""
    row = load_state(db, for_update=True)
    data = dict(row.data or {})
    link = data.get("counter_link")
    if not link:
        link = f"counter-{uuid.uuid4().hex[:12]}"
        row.data = {**data, "counter_link": link}
        flag_modified(row, "data")
        db.flush()
    return link


def is_counter_link(db: Session, link_id: str) -> bool:
    row = load_state(db)
    return bool(link_id) and (row.data or {}).get("counter_link") == link_id


def counter_url(settings: Settings, link_id: str) -> str:
    return f"{settings.public_web_url.rstrip('/')}/pay/{link_id}"


def qr_svg(url: str) -> str:
    """The QR code as a standalone SVG (pure Python, segno), dark modules on white."""
    buf = io.BytesIO()
    segno.make(url, error="m").save(
        buf, kind="svg", scale=8, border=2, dark="#0b2a30", light="#ffffff", xmldecl=False,
        svgns=True, title="Payment QR code",
    )  # fmt: skip
    return buf.getvalue().decode()


# ---- Alerts ----------------------------------------------------------------------------------
def payment_alerts(db: Session, today: date) -> list[dict]:
    """One info alert per card payment in the last week (fields of routers/alerts.AlertOut)."""
    out = []
    since = today - timedelta(days=ALERT_DAYS)
    for o in paid_orders(db):
        if o.status != "paid" or not o.paid_on or o.paid_on < since:
            continue
        en, el = _what(o)
        m_en, m_el = METHOD_LABELS.get(o.method or "card", METHOD_LABELS["card"])
        out.append(
            {
                "id": f"jcc:{o.order_id}",
                "kind": "payment",
                "severity": "info",
                "title": f"{en} by {m_en}",
                "title_el": f"{el} με {m_el}",
                "body": (
                    f"{eur(o.amount_cents)} received through JCC on {day(o.paid_on)}. "
                    "It's in your forecast; the bank shows it once JCC settles."
                ),
                "body_el": (
                    f"Εισπράχθηκαν {eur(o.amount_cents, 'el')} μέσω JCC στις "
                    f"{day(o.paid_on, 'el')}. "
                    "Είναι ήδη στην πρόβλεψη· η τράπεζα θα τα δείξει όταν γίνει η εκκαθάριση."
                ),
                "date": o.paid_on,
                "amount_cents": o.amount_cents,
                "href": "/invoices",
                "link_label": "See invoices",
                "link_label_el": "Δείτε τα τιμολόγια",
            }
        )
    return out

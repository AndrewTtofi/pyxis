"""Jinius backed by the demo scenario (app/demo/scenario.py). Used when MOCK_MODE=true.

Invoices, bills and sales come from the scenario. The network features are a mock gateway with
persistent state (`jinius_state` row 1, see mock_store.py):
- Supplier invitations: suppliers marked `on_jinius=False` in the scenario are not on the network
  until invited.
- Tenders: every invited supplier replies about 45 seconds after the request (or at once with the
  "simulate replies" demo control). The supplier Pyxis picked quotes its listed price; the others
  quote 1-2% under their listing, so the comparison has something to weigh.
- Marketplace: one shop per business, created as a draft (Jinius reviews it before it goes live).
- Remittance: a file is valid when its counts and totals add up; a submitted batch is "Submitted"
  with its payments "Pending" (a signatory approves them in 1bank), once per batch number.
Nothing is sent anywhere.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

from app.demo.scenario import SUPPLIER_BY_ID, build_scenario
from app.integrations.jinius.base import (
    Bill,
    Invitation,
    Invoice,
    InvoiceStatus,
    JiniusClient,
    NetworkMember,
    RemittanceAdvice,
    RemittanceCheck,
    RemittanceSubmission,
    Sale,
    Shop,
    ShopDraft,
    Tender,
    TenderReply,
    TenderRequest,
)
from app.integrations.jinius.mock_store import DbStore, Store

REPLY_DELAY = timedelta(seconds=45)
SHOP_PREVIEW_PATH = "/jinius#shop"


def _now() -> datetime:
    return datetime.now(UTC)


def _next(state: dict[str, Any], prefix: str) -> str:
    """The next id for one kind of record (INV-0001, TND-0001, SHOP-0001: separate counters)."""
    counters = state.setdefault("counters", {})
    counters[prefix] = int(counters.get(prefix, 0)) + 1
    return f"{prefix}-{counters[prefix]:04d}"


def reply_price(listed_cents: int, position: int) -> int:
    """What an invitee quotes: the picked supplier (position 0) its listing, the others 1-2% less,
    to the nearest 10 cents."""
    if position == 0:
        return listed_cents
    pct = min(position, 2)
    return round(listed_cents * (100 - pct) / 100 / 10) * 10


def _replies(t: Tender, now: datetime) -> list[TenderReply]:
    return [
        TenderReply(
            reply_id=f"{t.tender_id}-R{i + 1}",
            offer_id=inv.offer_id,
            supplier=inv.supplier,
            unit_price_cents=reply_price(int(inv.listing.get("unit_price_cents", 0)), i),
            delivery_days=int(inv.listing.get("delivery_days") or 0),
            received_at=now,
        )
        for i, inv in enumerate(t.invitees)
    ]


class MockJiniusClient(JiniusClient):
    metrics_mode = "mock"  # pyxis_integration_calls{mode=...} (app/metrics.py)

    def __init__(self, today: date | None = None, store: Store | None = None) -> None:
        self._today = today
        self._store: Store = store or DbStore()

    @property
    def _scenario(self):
        return build_scenario(self._today or date.today())

    async def list_invoices(self, status: InvoiceStatus | None = None) -> list[Invoice]:
        return [i for i in self._scenario.invoices if status is None or i.status == status]

    async def get_invoice(self, invoice_id: str) -> Invoice:
        for invoice in self._scenario.invoices:
            if invoice.invoice_id == invoice_id:
                return invoice
        raise KeyError(invoice_id)

    async def list_sales(self, start: date, end: date) -> list[Sale]:
        return [s for s in self._scenario.sales if start <= s.date <= end]

    async def list_bills(self) -> list[Bill]:
        return list(self._scenario.bills)

    # ---- Network: supplier invitations (J2) ---------------------------------------------------
    async def network_status(self, supplier_ids: list[str]) -> list[NetworkMember]:
        invitations = self._store.read()["invitations"]
        out = []
        for sid in supplier_ids:
            known = SUPPLIER_BY_ID.get(sid)
            inv = invitations.get(sid)
            out.append(
                NetworkMember(
                    supplier_id=sid,
                    on_jinius=bool(known and known.on_jinius),
                    invited=inv is not None,
                    invited_at=inv["sent_at"] if inv else None,
                )
            )
        return out

    async def invite_supplier(
        self, supplier_id: str, supplier_name: str, email: str, message: str
    ) -> Invitation:
        def go(state: dict[str, Any]) -> Invitation:
            if supplier_id in state["invitations"]:
                return Invitation.model_validate(state["invitations"][supplier_id])
            inv = Invitation(
                invitation_id=_next(state, "INV"),
                supplier_id=supplier_id,
                supplier_name=supplier_name,
                email=email,
                message=message,
                sent_at=_now(),
            )
            state["invitations"][supplier_id] = inv.model_dump(mode="json")
            return inv

        return self._store.mutate(go)

    # ---- Network: Tenders (J3) ----------------------------------------------------------------
    async def create_tender(self, request: TenderRequest) -> Tender:
        def go(state: dict[str, Any]) -> Tender:
            now = _now()
            t = Tender(
                tender_id=_next(state, "TND"),
                **request.model_dump(),
                created_at=now,
                replies_due_at=now + REPLY_DELAY,
            )
            state["tenders"][t.tender_id] = t.model_dump(mode="json")
            return t

        return self._store.mutate(go)

    def _arrive(self, state: dict[str, Any], now: datetime, force_id: str | None = None) -> None:
        for tid, raw in state["tenders"].items():
            t = Tender.model_validate(raw)
            if t.status != "open" or (tid != force_id and now < t.replies_due_at):
                continue
            t.replies = _replies(t, now)
            t.status = "replies_in"
            state["tenders"][tid] = t.model_dump(mode="json")

    async def list_tenders(self) -> list[Tender]:
        now = _now()
        state = self._store.read()
        due = any(
            t["status"] == "open" and datetime.fromisoformat(t["replies_due_at"]) <= now
            for t in state["tenders"].values()
        )
        if due:

            def go(s: dict[str, Any]) -> dict[str, Any]:
                self._arrive(s, now)
                return s

            state = self._store.mutate(go)
        tenders = [Tender.model_validate(t) for t in state["tenders"].values()]
        return sorted(tenders, key=lambda t: t.created_at, reverse=True)

    async def simulate_replies(self, tender_id: str) -> Tender:
        def go(state: dict[str, Any]) -> Tender:
            if tender_id not in state["tenders"]:
                raise KeyError(tender_id)
            self._arrive(state, _now(), force_id=tender_id)
            return Tender.model_validate(state["tenders"][tender_id])

        return self._store.mutate(go)

    async def award_tender(self, tender_id: str, reply_id: str) -> Tender:
        def go(state: dict[str, Any]) -> Tender:
            if tender_id not in state["tenders"]:
                raise KeyError(tender_id)
            t = Tender.model_validate(state["tenders"][tender_id])
            if t.status != "replies_in":
                raise ValueError(f"Tender is {t.status}")
            if not any(r.reply_id == reply_id for r in t.replies):
                raise KeyError(reply_id)
            t.status, t.awarded_reply_id, t.awarded_at = "awarded", reply_id, _now()
            state["tenders"][tender_id] = t.model_dump(mode="json")
            return t

        return self._store.mutate(go)

    # ---- Network: Marketplace shop (J4) -------------------------------------------------------
    async def create_shop(self, draft: ShopDraft) -> Shop:
        def go(state: dict[str, Any]) -> Shop:
            if state.get("shop"):
                return Shop.model_validate(state["shop"])
            shop = Shop(
                **draft.model_dump(),
                shop_id=_next(state, "SHOP"),
                created_at=_now(),
                preview_path=SHOP_PREVIEW_PATH,
            )
            state["shop"] = shop.model_dump(mode="json")
            return shop

        return self._store.mutate(go)

    async def get_shop(self) -> Shop | None:
        raw = self._store.read().get("shop")
        return Shop.model_validate(raw) if raw else None

    # ---- Remittance management and payment records ---------------------------------------------
    async def validate_remittance(self, advice: RemittanceAdvice) -> RemittanceCheck:
        errors = []
        for pay in advice.payments:
            if pay.invoices and sum(i.amount_cents for i in pay.invoices) != pay.amount_cents:
                errors.append(
                    {
                        "errorCode": "AmountMismatch",
                        "errorDescription": "Invoice amounts do not add up to the payment",
                        "company": pay.supplier_name,
                        "field": "amount",
                    }
                )
        status = "ValidationFailed" if errors else "ValidationSuccessful"
        return RemittanceCheck(status=status, errors=errors)

    async def submit_remittance(self, advice: RemittanceAdvice) -> RemittanceSubmission:
        check = await self.validate_remittance(advice)

        def go(state: dict[str, Any]) -> RemittanceSubmission:
            prev = state["remittances"].get(advice.remittance_advice_id)
            if prev:
                return RemittanceSubmission.model_validate({**prev, "already_submitted": True})
            ok = check.status == "ValidationSuccessful"
            sub = RemittanceSubmission(
                processing_id=_next(state, "RMT"),
                batch_no=advice.remittance_advice_id,
                status="Submitted" if ok else "ValidationFailed",
                payments_status="Pending" if ok else "Unspecified",
                errors=check.errors,
            )
            state["remittances"][advice.remittance_advice_id] = sub.model_dump(mode="json")
            return sub

        return self._store.mutate(go)

    async def remittance_status(self, processing_id: str) -> RemittanceSubmission:
        for raw in self._store.read()["remittances"].values():
            if raw["processing_id"] == processing_id:
                return RemittanceSubmission.model_validate(raw)
        raise KeyError(processing_id)

    async def mark_bill_paid(
        self, bill: Bill, paid_on: date, reference: str, comment: str = ""
    ) -> dict[str, Any]:
        def go(state: dict[str, Any]) -> dict[str, Any]:
            if bill.bill_id in state["paid_marks"]:
                return {"invoice_id": bill.bill_id, "status": "already_recorded"}
            state["paid_marks"][bill.bill_id] = {"on": paid_on.isoformat(), "ref": reference}
            return {"invoice_id": bill.bill_id, "status": "recorded"}

        return self._store.mutate(go)

    async def einvoice_status(self, invoice_id: str) -> dict[str, Any]:
        inv = await self.get_invoice(invoice_id)
        return {"invoice_id": inv.invoice_id, "document_number": inv.number, "jinius_status": None}

"""Jinius Integrations API payloads -> Pyxis models (docs/jinius-api-reference.md §5).

Jinius sends money as decimal euros (doubles) and dates as ISO date-times; Pyxis uses integer
cents and dates. Pure functions, so the tests can feed them documented shapes directly.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.integrations.jinius.base import (
    Bill,
    Invoice,
    InvoiceStatus,
    RemittanceAdvice,
    Sale,
    Shop,
)

# Jinius invoice statuses (technical guide, "Invoice Flows and Statuses")
CLOSED = {"Voided", "Rejected"}
PAID = "Paid"
# Payments that count as money received (rejected ones are never listed; manual ones pending the
# issuer's acceptance are listed but not yet settled)
SETTLED_PAYMENTS = {"Successful", "Completed", "Paid", "Accepted"}
PUBLIC_WORDS = (
    "municipality", "ministry", "government", "republic of cyprus", "school", "δήμος",
    "υπουργείο", "κυβέρνηση", "σχολ", "public",
)  # fmt: skip


def cents(value: Any) -> int:
    """Decimal euros (number or numeric string) -> integer cents, half up."""
    if value in (None, ""):
        return 0
    return int((Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def euros(amount_cents: int) -> float:
    """Integer cents -> a 2-decimal euro amount for Jinius request bodies."""
    return float(Decimal(amount_cents) / 100)


def to_date(value: Any) -> date | None:
    if not value:
        return None
    s = str(value).strip()
    try:
        if len(s) == 10:
            return date.fromisoformat(s)
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _party(doc: dict[str, Any], side: str) -> tuple[str, str]:
    """(id, name) of the issuer or recipient: VAT number first, then TIN, then registration."""
    pid = (
        doc.get(f"{side}VatNumber")
        or doc.get(f"{side}TaxIdNumber")
        or doc.get(f"{side}CompanyRegistrationNumber")
        or ""
    )
    details = doc.get(f"{side}LegalEntityDetails") or {}
    name = details.get("registeredBusinessName") or pid or "Unknown"
    return str(pid), str(name)


def settled_cents(doc: dict[str, Any]) -> int:
    return sum(
        cents(p.get("amount"))
        for p in doc.get("payments") or []
        if (p.get("status") or "Successful") in SETTLED_PAYMENTS
    )


def last_payment_date(doc: dict[str, Any]) -> date | None:
    dates = [to_date(p.get("invoicePaymentDate")) for p in doc.get("payments") or []]
    dates = [d for d in dates if d]
    return max(dates) if dates else to_date(doc.get("modificationDate"))


def _outstanding(doc: dict[str, Any]) -> int:
    return max(cents(doc.get("totalAmount")) - settled_cents(doc), 0)


def is_public(name: str) -> bool:
    n = name.lower()
    return any(w in n for w in PUBLIC_WORDS)


def invoice_from_doc(doc: dict[str, Any], today: date) -> Invoice:
    """A receivable invoice (we are the issuer)."""
    status_raw = doc.get("status") or ""
    issue = to_date(doc.get("issueDate")) or today
    due = to_date(doc.get("dueDate")) or issue
    cust_id, cust_name = _party(doc, "recipient")
    paid_date = None
    if status_raw == PAID:
        status, amount = InvoiceStatus.PAID, cents(doc.get("totalAmount"))
        paid_date = last_payment_date(doc)
    elif status_raw in CLOSED:
        status, amount = InvoiceStatus.CANCELLED, cents(doc.get("totalAmount"))
    else:  # WaitingApproval, Approved, InReview: still to collect (what is left of it)
        amount = _outstanding(doc)
        status = InvoiceStatus.OVERDUE if due < today else InvoiceStatus.OPEN
    return Invoice(
        invoice_id=str(doc.get("id") or doc.get("documentNumber")),
        number=str(doc.get("documentNumber") or doc.get("id")),
        customer_id=cust_id or None,
        customer_name=cust_name,
        issue_date=issue,
        due_date=due,
        amount_cents=amount,
        currency=doc.get("currency") or "EUR",
        status=status,
        paid_date=paid_date,
        customer_type="public" if is_public(cust_name) else "private",
    )


def bill_from_doc(doc: dict[str, Any]) -> Bill | None:
    """A payable invoice (we are the recipient) still to pay; None when paid or closed."""
    if (doc.get("status") or "") in CLOSED | {PAID}:
        return None
    amount = _outstanding(doc)
    if amount <= 0:
        return None
    sup_id, sup_name = _party(doc, "issuer")
    issue = to_date(doc.get("issueDate"))
    due = to_date(doc.get("dueDate")) or issue or date.today()
    number = str(doc.get("documentNumber") or "")
    return Bill(
        bill_id=str(doc.get("id") or number),
        supplier_id=sup_id or sup_name,
        supplier_name=sup_name,
        supplier_iban="",  # Jinius documents carry no bank details (see the reference doc)
        description=doc.get("description") or f"Invoice {number}",
        due_date=due,
        latest_date=due,
        amount_cents=amount,
        currency=doc.get("currency") or "EUR",
        source="jinius",
        supplier_vat=doc.get("issuerVatNumber") or None,
        supplier_tin=doc.get("issuerTaxIdNumber") or None,
        supplier_reg_no=doc.get("issuerCompanyRegistrationNumber") or None,
        invoice_number=number or None,
        issue_date=issue,
    )


def sale_from_order(order: dict[str, Any]) -> Sale | None:
    """A marketplace order. The API's Order has no amounts, so amount_cents is 0 (count only)."""
    created = to_date(order.get("createdDate"))
    if created is None or order.get("orderState") in ("Refused", "Canceled", "Refunded"):
        return None
    return Sale(
        sale_id=str(order.get("orderId")),
        date=created,
        channel="Jinius marketplace",
        amount_cents=0,
    )


def shop_from_details(shop: dict[str, Any]) -> Shop:
    name = shop.get("shopName") or f"Shop {shop.get('shopId')}"
    addr = shop.get("address") or {}
    return Shop(
        shop_id=str(shop.get("shopId")),
        name=name,
        name_el=name,
        city=(addr.get("city") or "").title(),
        products=[],  # the API lists shops and orders, not products
        status="live",
        created_at=datetime.now(UTC),
        preview_path="/jinius#shop",
    )


def remittance_file(advice: RemittanceAdvice) -> dict[str, Any]:
    """The remittance advice JSON file (technical guide, "Remittance advice file")."""

    def supplier(p) -> dict[str, Any]:
        out = {"companyName": p.supplier_name}
        if p.supplier_tin:
            out["taxIdentificationNumber"] = p.supplier_tin
        if p.supplier_vat:
            out["vatNumber"] = p.supplier_vat
        if p.supplier_reg_no:
            out["companyRegistrationNumber"] = p.supplier_reg_no
        if p.supplier_email:
            out["email"] = p.supplier_email
        return out

    return {
        "groupHeader": {
            "remittanceAdviceId": advice.remittance_advice_id,
            "creationDateTime": advice.created_at.strftime("%Y-%m-%dT%H:%M:%S"),
            "executionDate": advice.execution_date.isoformat(),
            "numberOfPayments": len(advice.payments),
            "totalAmount": euros(advice.total_cents),
        },
        "payments": [
            {
                "paymentDetails": {
                    "debtorDetails": {"accountNumber": p.debtor_account_number},
                    "creditorDetails": {"iban": p.creditor_iban, "creditorName": p.creditor_name},
                    "amount": euros(p.amount_cents),
                    "currency": p.currency,
                    "paymentReference": p.payment_reference,
                },
                "supplier": supplier(p),
                "invoices": [
                    {
                        "buyerReferenceNumber": i.buyer_reference,
                        "supplierInvoiceNumber": i.supplier_invoice_number,
                        "amount": euros(i.amount_cents),
                        "currency": p.currency,
                        "discount": euros(i.discount_cents),
                        "issueDate": i.issue_date.isoformat(),
                    }
                    for i in p.invoices
                ],
            }
            for p in advice.payments
        ],
    }

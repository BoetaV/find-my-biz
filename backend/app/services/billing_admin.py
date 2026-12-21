"""Billing by hand: bank transfers, cancelled invoices, refunds and corrections."""

import uuid
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.clock import local_today, utc_now
from app.models import (
    AdMoney,
    Business,
    CardCharge,
    Invoice,
    InvoiceStatus,
    Payment,
    PaymentMethod,
    Subscription,
    SubscriptionStatus,
    User,
)
from app.schemas.billing import (
    AccountOut,
    AdminInvoiceOut,
    AdMoneyIn,
    InvoiceFilter,
    InvoicePage,
    PaymentToCheck,
    ToCheckOut,
    TransferIn,
)
from app.services import ad_money
from app.services.billing import (
    CHARGE_IN_PROGRESS,
    at_hour,
    invoice_fields,
    lock,
    log,
    settle,
    subscription_out,
)
from app.services.businesses import NotFoundError, RuleError


def _invoice_out(row: Invoice) -> AdminInvoiceOut:
    """Needs `invoice.business` to be loaded."""
    return AdminInvoiceOut.model_validate(
        {**invoice_fields(row), "business_id": row.business_id, "is_demo": row.business.is_demo}
    )


async def accounts(db: AsyncSession) -> list[AccountOut]:
    """Every business with a plan, or that ever paid in money for ads."""
    current = {
        row.business_id: row
        for row in await db.scalars(
            select(Subscription).where(Subscription.status != SubscriptionStatus.ended)
        )
    }
    rows = (
        await db.execute(
            select(Business.id, Business.name, Business.is_demo)
            .where(
                or_(Business.id.in_(current), Business.id.in_(select(AdMoney.business_id))),
            )
            .order_by(Business.name)
        )
    ).all()
    money = await ad_money.balances(db, [row.id for row in rows])
    return [
        AccountOut(
            business_id=row.id,
            business_name=row.name,
            is_demo=row.is_demo,
            subscription=subscription_out(current.get(row.id)),
            ad_money=money[row.id],
        )
        for row in rows
    ]


def _overdue() -> list[Any]:
    return [Invoice.status == InvoiceStatus.open, Invoice.due_on < local_today()]


async def list_invoices(
    db: AsyncSession, show: InvoiceFilter | None, limit: int, offset: int
) -> InvoicePage:
    where = _overdue() if show == "overdue" else [Invoice.status == show] if show else []
    total = await db.scalar(select(func.count()).select_from(Invoice).where(*where)) or 0
    rows = await db.scalars(
        select(Invoice)
        .options(joinedload(Invoice.business))
        .where(*where)
        .order_by(Invoice.number.desc())
        .limit(limit)
        .offset(offset)
    )
    return InvoicePage(total=total, items=[_invoice_out(row) for row in rows])


async def to_check(db: AsyncSession) -> ToCheckOut:
    payments = await db.scalars(
        select(Payment)
        .options(joinedload(Payment.invoice).joinedload(Invoice.business))
        .where(Payment.problem.is_not(None), Payment.resolved_at.is_(None))
        .order_by(Payment.received_at)
    )
    unknown = await db.scalars(
        select(Invoice)
        .options(joinedload(Invoice.business))
        .where(
            Invoice.status == InvoiceStatus.open,
            Invoice.card_charge == CardCharge.started,
            Invoice.updated_at < utc_now() - CHARGE_IN_PROGRESS,
        )
        .order_by(Invoice.number)
    )
    own = set(PaymentToCheck.model_fields) - {"invoice_reference", "business_name", "is_demo"}
    return ToCheckOut(
        payments=[
            PaymentToCheck.model_validate(
                {
                    **{field: getattr(row, field) for field in own},
                    "invoice_reference": row.invoice.reference,
                    "business_name": row.invoice.business.name,
                    "is_demo": row.invoice.business.is_demo,
                }
            )
            for row in payments
        ],
        unknown_charges=[_invoice_out(row) for row in unknown],
    )


async def counts(db: AsyncSession) -> tuple[int, int]:
    """Overdue invoices, and money we must look at."""
    overdue = await db.scalar(select(func.count()).select_from(Invoice).where(*_overdue()))
    found = await to_check(db)
    return overdue or 0, len(found.payments) + len(found.unknown_charges)


async def _locked(db: AsyncSession, invoice_id: uuid.UUID) -> Invoice:
    business_id = await db.scalar(select(Invoice.business_id).where(Invoice.id == invoice_id))
    if business_id is None:
        raise NotFoundError
    await lock(db, business_id)
    return await db.get_one(
        Invoice, invoice_id, options=[joinedload(Invoice.business)], populate_existing=True
    )


async def record_transfer(
    db: AsyncSession, admin: User, invoice_id: uuid.UUID, data: TransferIn
) -> AdminInvoiceOut:
    invoice = await _locked(db, invoice_id)
    if invoice.status != InvoiceStatus.open:
        raise RuleError("This invoice is not open any more. Refresh the page")
    if data.received_on > local_today():
        raise RuleError("That day has not come yet")
    if data.received_on < invoice.issued_on:
        raise RuleError("That is before the invoice was sent")
    row = await db.get_one(Subscription, invoice.subscription_id, populate_existing=True)
    received = at_hour(data.received_on, 12)
    payment = Payment(
        id=uuid.uuid4(),
        invoice_id=invoice.id,
        method=PaymentMethod.eft,
        reference=data.reference,
        amount_cents=invoice.total_cents,
        received_at=received,
    )
    db.add(payment)
    settle(db, invoice, row, received)
    detail = {"number": invoice.reference, "cents": payment.amount_cents}
    log(db, admin, "transfer_recorded", payment, **detail, **data.model_dump(mode="json"))
    result = _invoice_out(invoice)
    await db.commit()
    return result


async def void_invoice(
    db: AsyncSession, admin: User, invoice_id: uuid.UUID, note: str
) -> AdminInvoiceOut:
    """That month is then free. The plan goes on, with its next invoice on the usual day."""
    invoice = await _locked(db, invoice_id)
    if invoice.status != InvoiceStatus.open:
        raise RuleError("Only an unpaid invoice can be cancelled")
    invoice.status = InvoiceStatus.void
    log(db, admin, "invoice_voided", invoice, note=note)
    result = _invoice_out(invoice)
    await db.commit()
    return result


async def resolve_payment(
    db: AsyncSession, admin: User, payment_id: uuid.UUID, note: str
) -> ToCheckOut:
    payment = await db.get(Payment, payment_id, with_for_update=True, populate_existing=True)
    if payment is None:
        raise NotFoundError
    if payment.problem is None or payment.resolved_at:
        raise RuleError("There is nothing to sort out for this payment")
    payment.resolved_at, payment.resolution = utc_now(), note
    log(db, admin, "payment_resolved", payment, note=note)
    await db.commit()
    return await to_check(db)


async def correct_ad_money(
    db: AsyncSession, admin: User, business_id: uuid.UUID, data: AdMoneyIn
) -> None:
    await lock(db, business_id)
    free = (await ad_money.balance(db, business_id)).available_cents
    if data.amount_cents < 0 and -data.amount_cents > free:
        raise RuleError("That is more than this business has free for ads")
    row = AdMoney(id=uuid.uuid4(), business_id=business_id, **data.model_dump())
    db.add(row)
    log(db, admin, "ad_money_corrected", row, business=str(business_id), **data.model_dump())
    await db.commit()

"""Plans, invoices and payments.

Every change first locks the business. So a payment, a cancellation and a new invoice for one
business always happen one after the other. billing_admin.py holds what we do by hand.
"""

import asyncio
import calendar
import logging
import uuid
from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import LOCAL, local_today, utc_now
from app.core.config import get_settings
from app.integrations.payments import PaymentProvider, get_provider
from app.models import (
    PLANS,
    AdMoney,
    AuditLog,
    Business,
    BusinessStatus,
    CardCharge,
    Invoice,
    InvoiceStatus,
    Job,
    Payment,
    PaymentMethod,
    PaymentProblem,
    Subscription,
    SubscriptionStatus,
    User,
)
from app.schemas.billing import (
    BillingOut,
    CheckoutField,
    CheckoutOut,
    InvoiceDetail,
    InvoiceOut,
    PlanIn,
    PlanOut,
    SubscriptionOut,
)
from app.services import ad_money
from app.services.businesses import NotFoundError, RuleError

logger = logging.getLogger("billing")

DAYS_TO_PAY = 7
# This many days after the due date, an unpaid plan ends by itself.
DAYS_UNTIL_ENDED = 30
# A saved card is charged this long after the invoice, so the owner sees it coming.
DAYS_UNTIL_CHARGE = 2
# While a charge is this young, its answer may still be on the way.
CHARGE_IN_PROGRESS = timedelta(minutes=15)
_NUMBER_LOCK = 7_214_001

Sub = SubscriptionStatus


def month_after(day: date, billing_day: int) -> date:
    """The billing day in the next month, or the last day of a shorter month."""
    year, month = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
    return date(year, month, min(billing_day, calendar.monthrange(year, month)[1]))


def at_hour(day: date, hour: int) -> datetime:
    return datetime.combine(day, time(hour), LOCAL)


def log(db: AsyncSession, user: User | None, action: str, row: Any, **detail: Any) -> None:
    db.add(
        AuditLog(
            actor_id=user.id if user else None,
            action=f"billing.{action}",
            entity_type=type(row).__tablename__,
            entity_id=str(row.id),
            detail=detail,
        )
    )


async def lock(db: AsyncSession, business_id: uuid.UUID) -> Business:
    business: Business | None = await db.scalar(
        select(Business)
        .where(Business.id == business_id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    if business is None:
        raise NotFoundError
    return business


async def _current(db: AsyncSession, business_id: uuid.UUID) -> Subscription | None:
    row: Subscription | None = await db.scalar(
        select(Subscription)
        .where(Subscription.business_id == business_id, Subscription.status != Sub.ended)
        .execution_options(populate_existing=True)
    )
    return row


async def _open_invoice(db: AsyncSession, subscription: Subscription) -> Invoice | None:
    row: Invoice | None = await db.scalar(
        select(Invoice)
        .where(
            Invoice.subscription_id == subscription.id,
            Invoice.status == InvoiceStatus.open,
        )
        .execution_options(populate_existing=True)
    )
    return row


async def _issue(db: AsyncSession, subscription: Subscription, business: Business) -> None:
    today = local_today()
    if subscription.next_invoice_on != today:
        # Sent late, for example after a suspension. The owner still gets a full month.
        subscription.billing_day = today.day
    following = month_after(today, subscription.billing_day)
    await db.execute(select(func.pg_advisory_xact_lock(_NUMBER_LOCK)))
    last = await db.scalar(select(func.max(Invoice.number)))
    invoice = Invoice(
        id=uuid.uuid4(),
        number=(last or 0) + 1,
        business_id=business.id,
        subscription_id=subscription.id,
        billed_to=business.name,
        plan=subscription.plan,
        service_cents=subscription.price_cents,
        ad_cents=subscription.ad_budget_cents,
        issued_on=today,
        due_on=today + timedelta(days=DAYS_TO_PAY),
        period_start=today,
        period_end=following - timedelta(days=1),
    )
    subscription.next_invoice_on = following
    db.add(invoice)
    await db.flush()
    jobs = {
        "owner_invoice_new": utc_now(),
        "owner_invoice_late": at_hour(invoice.due_on + timedelta(days=1), 8),
    }
    if subscription.card_token:
        jobs["charge_card"] = at_hour(today + timedelta(days=DAYS_UNTIL_CHARGE), 9)
    db.add_all(Job(kind=kind, invoice_id=invoice.id, run_at=at) for kind, at in jobs.items())
    log(db, None, "invoice_issued", invoice, number=invoice.reference, cents=invoice.total_cents)


def _end(subscription: Subscription) -> str | None:
    """Ends the plan now, and gives back the card to forget at the provider."""
    token, subscription.card_token = subscription.card_token, None
    subscription.status, subscription.ends_on = Sub.ended, local_today()
    return token


async def _forget_card(token: str | None) -> None:
    """We cannot charge it any more either way. This also removes it at the provider."""
    provider = get_provider()
    if not token or provider is None:
        return
    try:
        await asyncio.to_thread(provider.forget_card, token)
    except Exception as exc:
        logger.warning("a saved card was not removed at the provider: %s", type(exc).__name__)


# --- What people see ---


def plans() -> list[PlanOut]:
    return [
        PlanOut(plan=plan, price_cents=terms.price_cents, min_ad_cents=terms.min_ad_cents)
        for plan, terms in PLANS.items()
    ]


def subscription_out(row: Subscription | None) -> SubscriptionOut | None:
    if row is None:
        return None
    fields = set(SubscriptionOut.model_fields) - {"has_card"}
    return SubscriptionOut.model_validate(
        {**{f: getattr(row, f) for f in fields}, "has_card": row.card_token is not None}
    )


def invoice_fields(row: Invoice) -> dict[str, Any]:
    fields = set(InvoiceOut.model_fields) - {"is_overdue"}
    overdue = row.status == InvoiceStatus.open and row.due_on < local_today()
    return {**{f: getattr(row, f) for f in fields}, "is_overdue": overdue}


async def for_owner(db: AsyncSession, business: Business) -> BillingOut:
    rows = await db.scalars(
        select(Invoice)
        .where(Invoice.business_id == business.id)
        .order_by(Invoice.number.desc())
        .limit(60)
        .execution_options(populate_existing=True)
    )
    return BillingOut(
        subscription=subscription_out(await _current(db, business.id)),
        can_start=business.status == BusinessStatus.active,
        ad_money=await ad_money.balance(db, business.id),
        invoices=[InvoiceOut.model_validate(invoice_fields(row)) for row in rows],
    )


async def _own_invoice(db: AsyncSession, business: Business, invoice_id: uuid.UUID) -> Invoice:
    invoice: Invoice | None = await db.scalar(
        select(Invoice)
        .where(Invoice.id == invoice_id, Invoice.business_id == business.id)
        .execution_options(populate_existing=True)
    )
    if invoice is None:
        raise NotFoundError
    return invoice


async def invoice_for_owner(
    db: AsyncSession, business: Business, invoice_id: uuid.UUID
) -> InvoiceDetail:
    settings = get_settings()
    return InvoiceDetail.model_validate(
        {
            **invoice_fields(await _own_invoice(db, business, invoice_id)),
            "seller_name": settings.seller_name,
            "seller_details": settings.seller_details,
            "bank_details": settings.bank_details,
            "can_pay_online": get_provider() is not None,
        }
    )


# --- What the owner does ---


async def choose_plan(
    db: AsyncSession, owner: User, business: Business, data: PlanIn
) -> BillingOut:
    """Starts a plan with its first invoice, or changes the plan from the next invoice on."""
    business = await lock(db, business.id)
    if business.status != BusinessStatus.active:
        raise RuleError("Your page must be live before you can start a plan")
    today = local_today()
    row = await _current(db, business.id)
    if row and row.ends_on and row.ends_on < today:  # over, but the worker has not seen it yet
        row.status = Sub.ended
        await db.flush()
        row = None
    if row is None:
        row = Subscription(
            id=uuid.uuid4(),
            business_id=business.id,
            plan=data.plan,
            price_cents=PLANS[data.plan].price_cents,
            ad_budget_cents=data.ad_budget_cents,
            next_invoice_on=today,
            billing_day=today.day,
        )
        db.add(row)
        await db.flush()
        await _issue(db, row, business)
    else:
        if await _open_invoice(db, row):
            raise RuleError("Pay the open invoice first, or cancel the plan")
        if row.plan != data.plan:
            row.plan, row.price_cents = data.plan, PLANS[data.plan].price_cents
        row.ad_budget_cents = data.ad_budget_cents
        row.status, row.ends_on = Sub.active, None
    log(db, owner, "plan_chosen", row, price_cents=row.price_cents, **data.model_dump(mode="json"))
    await db.commit()
    return await for_owner(db, business)


async def cancel(db: AsyncSession, owner: User, business: Business) -> BillingOut:
    """Stops right away when the month is not paid, and after the paid month when it is."""
    business = await lock(db, business.id)
    row = await _current(db, business.id)
    if row is None or row.status != Sub.active:
        raise RuleError("You have no plan to cancel")
    invoice = await _open_invoice(db, row)
    if invoice:
        invoice.status = InvoiceStatus.void
        log(db, owner, "invoice_voided", invoice, note="The owner cancelled the plan")
    last_paid = row.next_invoice_on - timedelta(days=1)
    token = _end(row)
    if invoice is None and last_paid >= local_today():
        row.status, row.ends_on = Sub.cancelled, last_paid
    log(db, owner, "plan_cancelled", row, ends_on=str(row.ends_on))
    await db.commit()
    await _forget_card(token)
    return await for_owner(db, business)


async def remove_card(db: AsyncSession, owner: User, business: Business) -> BillingOut:
    business = await lock(db, business.id)
    row = await _current(db, business.id)
    if row is None or row.card_token is None:
        raise RuleError("You have no saved card")
    token, row.card_token = row.card_token, None
    log(db, owner, "card_removed", row)
    await db.commit()
    await _forget_card(token)
    return await for_owner(db, business)


def _item_name(invoice: Invoice) -> str:
    return f"{get_settings().seller_name} invoice {invoice.reference}"


async def checkout(
    db: AsyncSession, owner: User, business: Business, invoice_id: uuid.UUID, *, save_card: bool
) -> CheckoutOut:
    invoice = await _own_invoice(db, business, invoice_id)
    if invoice.status != InvoiceStatus.open:
        raise RuleError("This invoice is not open any more. Refresh the page")
    provider = get_provider()
    if provider is None:
        raise RuleError("Online payment is not available yet. Please pay by bank transfer")
    young = invoice.updated_at > utc_now() - CHARGE_IN_PROGRESS
    if invoice.card_charge == CardCharge.started and young:
        raise RuleError("Your saved card is being charged. Please check again in 15 minutes")
    form = provider.checkout(
        str(invoice.id),
        _item_name(invoice),
        invoice.total_cents,
        f"/dashboard/billing/{invoice.id}",
        save_card=save_card,
    )
    if save_card:  # keep a record of what they agreed to
        log(db, owner, "card_agreed", invoice)
        await db.commit()
    return CheckoutOut(
        url=form.url, fields=[CheckoutField(name=name, value=value) for name, value in form.fields]
    )


# --- Money that arrives ---


def settle(db: AsyncSession, invoice: Invoice, row: Subscription, received: datetime) -> None:
    """Marks an open invoice as paid. The caller holds the lock and adds the payment."""
    invoice.status, invoice.paid_at = InvoiceStatus.paid, received
    if invoice.card_charge == CardCharge.started:
        invoice.card_charge = CardCharge.paid
    if invoice.ad_cents:
        db.add(
            AdMoney(
                business_id=invoice.business_id,
                invoice_id=invoice.id,
                amount_cents=invoice.ad_cents,
            )
        )
    if received.astimezone(LOCAL).date() > invoice.due_on:
        # New ads were paused, so the paid month starts now.
        today = local_today()
        row.billing_day, row.next_invoice_on = today.day, month_after(today, today.day)
        invoice.period_start = today
        invoice.period_end = row.next_invoice_on - timedelta(days=1)
    db.add(Job(kind="owner_invoice_paid", invoice_id=invoice.id))


async def _receive(
    db: AsyncSession,
    invoice_id: uuid.UUID,
    reference: str,
    amount_cents: int,
    fee_cents: int,
    card_token: str | None = None,
) -> None:
    """One payment from the provider. Safe to call again with the same reference."""
    business_id = await db.scalar(select(Invoice.business_id).where(Invoice.id == invoice_id))
    if business_id is None:
        raise NotFoundError
    await lock(db, business_id)
    known = await db.scalar(
        select(Payment).where(
            Payment.method == PaymentMethod.payfast, Payment.reference == reference
        )
    )
    if known:
        # The answer to a card charge has no fee yet. The message that follows does.
        known.fee_cents = known.fee_cents or fee_cents
        await db.commit()
        return
    invoice = await db.get_one(Invoice, invoice_id, populate_existing=True)
    row = await db.get_one(Subscription, invoice.subscription_id, populate_existing=True)
    problem = None
    if invoice.status == InvoiceStatus.void:
        problem = PaymentProblem.invoice_void
    elif invoice.status == InvoiceStatus.paid:
        problem = PaymentProblem.already_paid
    elif amount_cents != invoice.total_cents:
        problem = PaymentProblem.wrong_amount
    now = utc_now()
    payment = Payment(
        id=uuid.uuid4(),
        invoice_id=invoice.id,
        method=PaymentMethod.payfast,
        reference=reference,
        amount_cents=amount_cents,
        fee_cents=fee_cents,
        received_at=now,
        problem=problem,
    )
    db.add(payment)
    if problem is None:
        settle(db, invoice, row, now)
        if card_token and row.status == Sub.active:
            row.card_token = card_token
    detail = {"number": invoice.reference, "cents": amount_cents, "problem": problem}
    log(db, None, "payment_received", payment, **detail)
    await db.commit()


async def take_notice(db: AsyncSession, provider: PaymentProvider, body: bytes) -> None:
    """A message from the provider. Raises NotTrustedError when it is not really from them."""
    notice = await asyncio.to_thread(provider.read_notice, body)
    if notice.cancelled and notice.card_token:
        row = await db.scalar(
            select(Subscription).where(Subscription.card_token == notice.card_token)
        )
        if row:
            row.card_token = None
            log(db, None, "card_removed", row)
            await db.commit()
    if not notice.paid:
        return
    try:
        if not notice.reference or notice.amount_cents <= 0:
            raise ValueError
        await _receive(
            db,
            uuid.UUID(notice.invoice_id),
            notice.reference,
            notice.amount_cents,
            notice.fee_cents,
            notice.card_token,
        )
    except (ValueError, NotFoundError):
        # A real payment that we cannot place. The number finds it in the provider's records.
        logger.error("payment %s belongs to no invoice of ours", notice.reference[:40])


async def charge_card(db: AsyncSession, invoice_id: uuid.UUID) -> None:
    """Charges a saved card at most once per invoice, even if we stop half-way."""
    provider = get_provider()
    invoice = await db.get(Invoice, invoice_id)
    if provider is None or invoice is None:
        return
    await lock(db, invoice.business_id)
    await db.refresh(invoice)
    row = await db.get_one(Subscription, invoice.subscription_id, populate_existing=True)
    if invoice.status != InvoiceStatus.open or invoice.card_charge or not row.card_token:
        return
    token, total, reference = row.card_token, invoice.total_cents, invoice.reference
    invoice.card_charge = CardCharge.started
    await db.commit()  # from here on, nobody starts a second charge for this invoice
    try:
        result = await asyncio.to_thread(
            provider.charge, token, str(invoice_id), _item_name(invoice), total
        )
    except Exception as exc:
        # It may or may not have gone through, so it stays "started" for an admin to look up.
        logger.error("no answer for the charge of %s: %s", reference, type(exc).__name__)
        return
    if result.paid:
        if result.reference:  # otherwise the provider's message brings the payment number
            await _receive(db, invoice_id, result.reference, total, 0)
        return
    await lock(db, invoice.business_id)
    await db.refresh(invoice)
    if invoice.status == InvoiceStatus.open:
        invoice.card_charge = CardCharge.failed
        db.add(Job(kind="owner_card_failed", invoice_id=invoice_id))
        log(db, None, "card_failed", invoice)
    await db.commit()


# --- Every hour ---


async def _issue_if_due(db: AsyncSession, business_id: uuid.UUID) -> None:
    business = await lock(db, business_id)
    row = await _current(db, business_id)
    if (
        row
        and row.status == Sub.active
        and row.next_invoice_on <= local_today()
        and business.status == BusinessStatus.active
        and not await _open_invoice(db, row)
    ):
        await _issue(db, row, business)
    await db.commit()


async def _end_if_unpaid(db: AsyncSession, business_id: uuid.UUID, before: date) -> None:
    await lock(db, business_id)
    row = await _current(db, business_id)
    invoice = await _open_invoice(db, row) if row else None
    token = None
    if row and invoice and invoice.due_on < before:
        invoice.status = InvoiceStatus.void
        token = _end(row)
        db.add(Job(kind="owner_plan_ended", invoice_id=invoice.id))
        log(db, None, "plan_ended_unpaid", row, number=invoice.reference)
    await db.commit()
    await _forget_card(token)


async def run_billing(db: AsyncSession) -> None:
    """Sends due invoices and ends plans. Running it twice changes nothing."""
    today = local_today()
    due = await db.scalars(
        select(Subscription.business_id)
        .join(Business, Business.id == Subscription.business_id)
        .where(
            Subscription.status == Sub.active,
            Subscription.next_invoice_on <= today,
            Business.status == BusinessStatus.active,
        )
    )
    for business_id in due.all():
        await _issue_if_due(db, business_id)

    over = await db.scalars(
        select(Subscription)
        .where(Subscription.status == Sub.cancelled, Subscription.ends_on < today)
        .with_for_update(skip_locked=True)
    )
    for row in over:
        row.status = Sub.ended
    await db.commit()

    before = today - timedelta(days=DAYS_UNTIL_ENDED)
    unpaid = await db.scalars(
        select(Invoice.business_id).where(
            Invoice.status == InvoiceStatus.open, Invoice.due_on < before
        )
    )
    for business_id in unpaid.all():
        await _end_if_unpaid(db, business_id, before)

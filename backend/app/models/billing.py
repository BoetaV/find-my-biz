"""Plans, invoices, payments and the money each business has paid in for ads."""

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IdMixin, TimestampMixin
from app.models.business import Business


class Plan(StrEnum):
    """Paid plans. A business without one is on the free plan."""

    promote = "promote"
    grow = "grow"


@dataclass(frozen=True)
class Terms:
    price_cents: int
    # The least a business pays in for ads each month. It is billed apart from the price.
    min_ad_cents: int


# A new price applies to new subscriptions only: each one keeps the price it was started with.
PLANS = {
    Plan.promote: Terms(price_cents=34900, min_ad_cents=30000),
    Plan.grow: Terms(price_cents=99900, min_ad_cents=80000),
}


class SubscriptionStatus(StrEnum):
    active = "active"
    cancelled = "cancelled"  # paid up, and stops on ends_on
    ended = "ended"


class InvoiceStatus(StrEnum):
    open = "open"
    paid = "paid"
    void = "void"


class CardCharge(StrEnum):
    """One try per invoice. "started" with no result means: look it up at the provider."""

    started = "started"
    paid = "paid"
    failed = "failed"


class PaymentMethod(StrEnum):
    payfast = "payfast"
    eft = "eft"


class PaymentProblem(StrEnum):
    """Money that arrived but does not settle the invoice. An admin refunds or sorts it out."""

    wrong_amount = "wrong_amount"
    already_paid = "already_paid"
    invoice_void = "invoice_void"


def _one_of(column: str, values: type[StrEnum]) -> CheckConstraint:
    listed = ", ".join(f"'{v}'" for v in values)
    return CheckConstraint(f"{column} IN ({listed})", name=column)


class Subscription(IdMixin, TimestampMixin, Base):
    __tablename__ = "subscriptions"
    __table_args__ = (
        _one_of("plan", Plan),
        _one_of("status", SubscriptionStatus),
        CheckConstraint("price_cents > 0 AND ad_budget_cents >= 0", name="money"),
        CheckConstraint("billing_day BETWEEN 1 AND 31", name="billing_day"),
        CheckConstraint("(status = 'active') = (ends_on IS NULL)", name="end_known"),
        Index(
            "uq_subscriptions_one_per_business",
            "business_id",
            unique=True,
            postgresql_where=text("status <> 'ended'"),
        ),
        Index("ix_subscriptions_business_id", "business_id"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id"))
    plan: Mapped[str] = mapped_column(String(16))
    price_cents: Mapped[int]
    ad_budget_cents: Mapped[int]
    status: Mapped[str] = mapped_column(String(16), default="active", server_default="active")
    # The next month starts, and its invoice goes out, on this day.
    next_invoice_on: Mapped[date]
    # 31 becomes the last day in shorter months, and 31 again after that.
    billing_day: Mapped[int]
    # The last day of a cancelled or ended plan.
    ends_on: Mapped[date | None]
    # The provider's name for a saved card. Never log it or send it to the browser.
    card_token: Mapped[str | None] = mapped_column(String(64))


class Invoice(IdMixin, TimestampMixin, Base):
    __tablename__ = "invoices"
    __table_args__ = (
        _one_of("plan", Plan),
        _one_of("status", InvoiceStatus),
        _one_of("card_charge", CardCharge),
        CheckConstraint("service_cents > 0 AND ad_cents >= 0", name="money"),
        CheckConstraint("period_start <= period_end", name="period"),
        CheckConstraint("(status = 'paid') = (paid_at IS NOT NULL)", name="paid_dated"),
        # Nobody gets a second bill while the first is unpaid.
        Index(
            "uq_invoices_one_open",
            "subscription_id",
            unique=True,
            postgresql_where=text("status = 'open'"),
        ),
    )

    # Counts up without gaps, as an invoice number should.
    number: Mapped[int] = mapped_column(unique=True)
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id"), index=True)
    subscription_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("subscriptions.id"), index=True)
    billed_to: Mapped[str] = mapped_column(String(120))
    plan: Mapped[str] = mapped_column(String(16))
    service_cents: Mapped[int]
    ad_cents: Mapped[int]
    issued_on: Mapped[date]
    due_on: Mapped[date]
    period_start: Mapped[date]
    period_end: Mapped[date]
    status: Mapped[str] = mapped_column(String(8), default="open", server_default="open")
    paid_at: Mapped[datetime | None]
    card_charge: Mapped[str | None] = mapped_column(String(8))

    business: Mapped[Business] = relationship(lazy="raise")

    @property
    def total_cents(self) -> int:
        return self.service_cents + self.ad_cents

    @property
    def reference(self) -> str:
        return f"KH-{self.number:06}"


class Payment(IdMixin, Base):
    """Every amount that reached us, once. Nothing is thrown away, even when it does not fit."""

    __tablename__ = "payments"
    __table_args__ = (
        _one_of("method", PaymentMethod),
        _one_of("problem", PaymentProblem),
        CheckConstraint("amount_cents > 0 AND fee_cents >= 0", name="money"),
        CheckConstraint("resolved_at IS NULL OR problem IS NOT NULL", name="resolved_problem"),
        # The provider can tell us about the same payment many times. Bank references do repeat.
        Index(
            "uq_payments_payfast_reference",
            "reference",
            unique=True,
            postgresql_where=text("method = 'payfast'"),
        ),
    )

    invoice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("invoices.id"), index=True)
    method: Mapped[str] = mapped_column(String(16))
    # The provider's payment number, or what the bank statement says.
    reference: Mapped[str] = mapped_column(String(100))
    amount_cents: Mapped[int]
    fee_cents: Mapped[int] = mapped_column(default=0, server_default="0")
    received_at: Mapped[datetime]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    problem: Mapped[str | None] = mapped_column(String(16))
    resolved_at: Mapped[datetime | None]
    resolution: Mapped[str] = mapped_column(String(300), default="", server_default="")

    invoice: Mapped[Invoice] = relationship(lazy="raise")


class AdMoney(IdMixin, Base):
    """Append-only. Money paid in for ads, and corrections. Spend comes from CampaignFigures."""

    __tablename__ = "ad_money"
    __table_args__ = (
        CheckConstraint("amount_cents <> 0", name="not_zero"),
        CheckConstraint("invoice_id IS NOT NULL OR note <> ''", name="explained"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id"), index=True)
    at: Mapped[datetime] = mapped_column(server_default=func.now())
    amount_cents: Mapped[int]
    # An invoice adds its ad money once.
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("invoices.id"), unique=True)
    note: Mapped[str] = mapped_column(String(300), default="", server_default="")

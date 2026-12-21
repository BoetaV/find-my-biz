import uuid
from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from app.models.billing import (
    PLANS,
    CardCharge,
    InvoiceStatus,
    PaymentMethod,
    PaymentProblem,
    Plan,
    SubscriptionStatus,
)
from app.schemas.business import FromRow, Strict

Note = Annotated[str, StringConstraints(min_length=3, max_length=300)]
InvoiceFilter = Literal["open", "overdue", "paid", "void"]


class PlanOut(FromRow):
    plan: Plan
    price_cents: int
    min_ad_cents: int


class PlanIn(Strict):
    plan: Plan
    ad_budget_cents: Annotated[int, Field(ge=0, le=10_000_000)]

    @model_validator(mode="after")
    def enough_for_ads(self) -> Self:
        if self.ad_budget_cents < PLANS[self.plan].min_ad_cents:
            raise ValueError("The ad money is below the minimum for this plan")
        return self


class SubscriptionOut(FromRow):
    plan: Plan
    price_cents: int
    ad_budget_cents: int
    status: SubscriptionStatus
    next_invoice_on: date
    ends_on: date | None
    has_card: bool


class AdBalance(FromRow):
    """Paid in = spent + kept for ads + free to use. Free is below zero after overspending."""

    paid_in_cents: int
    spent_cents: int
    held_cents: int
    available_cents: int


class InvoiceOut(FromRow):
    id: uuid.UUID
    reference: str
    billed_to: str
    plan: Plan
    service_cents: int
    ad_cents: int
    total_cents: int
    issued_on: date
    due_on: date
    period_start: date
    period_end: date
    status: InvoiceStatus
    is_overdue: bool
    paid_at: datetime | None
    card_charge: CardCharge | None


class InvoiceDetail(InvoiceOut):
    seller_name: str
    seller_details: str
    bank_details: str
    can_pay_online: bool


class BillingOut(FromRow):
    # Empty on the free plan.
    subscription: SubscriptionOut | None
    # Only a live business can start a plan.
    can_start: bool
    ad_money: AdBalance
    invoices: list[InvoiceOut]


class CheckoutIn(Strict):
    # The owner ticked a box that is empty by default.
    save_card: bool = False


class CheckoutField(FromRow):
    name: str
    value: str


class CheckoutOut(FromRow):
    url: str
    fields: list[CheckoutField]


# --- Admin ---


class AccountOut(FromRow):
    business_id: uuid.UUID
    business_name: str
    is_demo: bool
    subscription: SubscriptionOut | None
    ad_money: AdBalance


class AdminInvoiceOut(InvoiceOut):
    business_id: uuid.UUID
    is_demo: bool


class InvoicePage(FromRow):
    total: int
    items: list[AdminInvoiceOut]


class PaymentToCheck(FromRow):
    id: uuid.UUID
    invoice_reference: str
    business_name: str
    is_demo: bool
    method: PaymentMethod
    reference: str
    amount_cents: int
    received_at: datetime
    problem: PaymentProblem


class ToCheckOut(FromRow):
    payments: list[PaymentToCheck]
    # A saved card was charged, but no answer came back.
    unknown_charges: list[AdminInvoiceOut]


class TransferIn(Strict):
    """A bank transfer of the full amount, as it stands on our bank statement."""

    received_on: date
    reference: Annotated[str, StringConstraints(min_length=2, max_length=100)]


class NoteIn(Strict):
    note: Note


class AdMoneyIn(Strict):
    """More than zero adds money, less than zero takes it out, for example after a refund."""

    amount_cents: Annotated[int, Field(ge=-10_000_000, le=10_000_000)]
    note: Note

    @model_validator(mode="after")
    def says_something(self) -> Self:
        if not self.amount_cents:
            raise ValueError("Give an amount")
        return self

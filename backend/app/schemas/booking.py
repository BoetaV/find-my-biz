import uuid
from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, StringConstraints, model_validator

from app.models.booking import BookingStatus
from app.models.business import PriceType
from app.models.review import HiddenFor
from app.schemas.auth import Email, Name, Phone
from app.schemas.business import FromRow, Strict

Token = Annotated[str, StringConstraints(min_length=20, max_length=64)]


class DaySlots(FromRow):
    day: date
    starts: list[datetime]


class BookingIn(Strict):
    # None asks for something that is not in the list. The customer then describes it.
    service_id: uuid.UUID | None
    starts_at: AwareDatetime
    name: Name
    phone: Phone
    email: Email | None = None
    suburb: Annotated[str, StringConstraints(min_length=2, max_length=120)]
    details: Annotated[str, StringConstraints(max_length=1000)] = ""
    # The words beside the box the customer ticked. None when they did not tick it.
    whatsapp_consent: Annotated[str, StringConstraints(min_length=20, max_length=400)] | None = None

    @model_validator(mode="after")
    def other_job_is_described(self) -> Self:
        if self.service_id is None and len(self.details) < 10:
            raise ValueError("Describe what you need")
        return self


class TokenIn(Strict):
    token: Token


class _BookingFields(FromRow):
    reference: str
    status: BookingStatus
    status_note: str | None
    service_name: str
    price_type: PriceType
    price_cents: int | None
    per_hour: bool
    callout_fee_cents: int | None
    starts_at: datetime
    ends_at: datetime
    suburb: str
    details: str


class OwnReviewOut(FromRow):
    """A customer's own review, also when we hid it from the public."""

    rating: int
    text: str
    reply: str | None
    hidden_for: HiddenFor | None


class CustomerBookingOut(_BookingFields):
    """What the customer sees through their private link."""

    business_name: str
    business_slug: str
    business_phone: str | None
    can_cancel: bool
    can_review: bool
    # How the public would see the customer's name.
    review_name: str
    review: OwnReviewOut | None
    whatsapp_updates: bool


class BookedOut(FromRow):
    manage_token: str


class OwnerBookingOut(_BookingFields):
    id: uuid.UUID
    customer_name: str
    customer_phone: str
    customer_email: str | None
    created_at: datetime
    # Whether we send this customer WhatsApp messages, and whether the last one failed.
    whatsapp: Literal["on", "failed"] | None
    # What the owner may change the status to right now.
    actions: list[BookingStatus]


class BookingPage(FromRow):
    total: int
    items: list[OwnerBookingOut]


class BookingSummary(FromRow):
    requests: int
    unfinished: int
    today: list[OwnerBookingOut]


class BookingStatusIn(Strict):
    status: BookingStatus
    note: Annotated[str, StringConstraints(max_length=500)] = ""


class TimeOffIn(Strict):
    starts_at: AwareDatetime
    ends_at: AwareDatetime

    @model_validator(mode="after")
    def in_order(self) -> Self:
        if self.starts_at >= self.ends_at:
            raise ValueError("The end must be after the start")
        return self


class TimeOffOut(FromRow):
    id: uuid.UUID
    starts_at: datetime
    ends_at: datetime
    # Bookings already made in this time. They stay in place until the owner changes them.
    clashes: int

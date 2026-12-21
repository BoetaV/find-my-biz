import uuid
from datetime import date, datetime
from typing import Annotated, Self

from pydantic import Field, StringConstraints, model_validator

from app.models.marketing import Channel, ClickType, LeadSource, LeadStatus, LostReason
from app.schemas.auth import Name, Phone
from app.schemas.business import FromRow, Strict

Code = Annotated[
    str, StringConstraints(to_upper=True, max_length=12, pattern=r"^[A-Za-z0-9]{4,12}$")
]
Rand = Annotated[int, Field(ge=0, le=100_000_000)]


class ClickIn(Strict):
    type: ClickType
    # Anything can be in a link, so an unknown code is ignored and never an error.
    code: Annotated[str, StringConstraints(max_length=40)] | None = None


class ClickOut(FromRow):
    """What the WhatsApp link needs. It comes from our data, never from the address."""

    name: str
    whatsapp_phone: str | None
    campaign_code: str | None


class SearchIn(Strict):
    trade: Annotated[str, StringConstraints(max_length=80)]
    place: Annotated[str, StringConstraints(max_length=120)]


class LeadIn(Strict):
    name: Name
    phone: Phone
    source: LeadSource
    wants: Annotated[str, StringConstraints(max_length=300)] = ""
    # The "Ref" in the customer's WhatsApp message.
    code: Code | None = None


class LeadStatusIn(Strict):
    status: LeadStatus
    lost_reason: LostReason | None = None

    @model_validator(mode="after")
    def reason_only_when_lost(self) -> Self:
        if (self.status is LeadStatus.lost) != (self.lost_reason is not None):
            raise ValueError("Give a reason when the job was lost, and only then")
        return self


class LeadOut(FromRow):
    id: uuid.UUID
    customer_name: str
    customer_phone: str
    wants: str
    source: LeadSource
    status: LeadStatus
    lost_reason: LostReason | None
    last_contact_at: datetime
    waiting_since: datetime | None
    # A booking request that is open decides this lead's status.
    has_open_booking: bool
    # Nobody answered for 24 hours.
    is_late: bool


class LeadPage(FromRow):
    total: int
    items: list[LeadOut]


class SourceResult(FromRow):
    source: LeadSource
    leads: int
    bookings: int


class CampaignCounts(FromRow):
    views: int
    whatsapp_taps: int
    leads: int
    # Requests that the business confirmed. Never clicks or leads.
    bookings: int


class CampaignResult(CampaignCounts):
    id: uuid.UUID
    name: str
    channel: Channel
    starts_on: date
    ends_on: date


class ResultsOut(CampaignCounts):
    month: date
    sources: list[SourceResult]
    campaigns: list[CampaignResult]
    late_leads: int
    # Median over the last 30 days, with the number of leads it is based on.
    reply_minutes: int | None
    replies: int


class CampaignIn(Strict):
    business_id: uuid.UUID
    name: Annotated[str, StringConstraints(min_length=2, max_length=80)]
    channel: Channel
    starts_on: date
    ends_on: date
    budget_cents: Rand = 0

    @model_validator(mode="after")
    def in_order(self) -> Self:
        if self.starts_on > self.ends_on:
            raise ValueError("The end must not be before the start")
        return self


class SpendIn(Strict):
    spend_cents: Rand


class CampaignOut(CampaignResult):
    code: str
    business_name: str
    business_slug: str
    budget_cents: int
    spend_cents: int
    # Empty while there is no confirmed booking.
    cost_per_booking_cents: int | None


class CampaignPage(FromRow):
    total: int
    items: list[CampaignOut]

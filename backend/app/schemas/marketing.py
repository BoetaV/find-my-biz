import uuid
from datetime import date, datetime
from typing import Annotated, Self

from pydantic import StringConstraints, model_validator

from app.models.marketing import (
    CampaignKind,
    Channel,
    ClickType,
    LeadSource,
    LeadStatus,
    LostReason,
)
from app.schemas.auth import Name, Phone
from app.schemas.business import FromRow, Strict

Code = Annotated[
    str, StringConstraints(to_upper=True, max_length=12, pattern=r"^[A-Za-z0-9]{4,12}$")
]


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
    # How often somebody opened the booking form. Many of them do not send it.
    booking_opens: int
    leads: int
    # Requests that the business confirmed. Never clicks or leads.
    bookings: int


class CampaignResult(CampaignCounts):
    id: uuid.UUID
    name: str
    kind: CampaignKind
    channel: Channel
    starts_on: date
    ends_on: date


class LinkOut(CampaignCounts):
    """The owner's own link for one place, with everything it brought in so far."""

    channel: Channel
    code: str
    # Both count where the visitor came from. The page, and straight into a WhatsApp chat.
    page_url: str
    whatsapp_url: str | None


class ResultsOut(CampaignCounts):
    month: date
    sources: list[SourceResult]
    campaigns: list[CampaignResult]
    late_leads: int
    # Median over the last 30 days, with the number of leads it is based on.
    reply_minutes: int | None
    replies: int

"""Campaigns, clicks and customer leads. A lead is a customer. See prospect.py for businesses."""

import secrets
import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Identity, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IdMixin, TimestampMixin
from app.models.business import Business


class Channel(StrEnum):
    """Where a campaign runs. Each value is also a LeadSource."""

    facebook = "facebook"
    instagram = "instagram"
    qr = "qr"
    referral = "referral"


class LeadSource(StrEnum):
    booking_form = "booking_form"
    whatsapp = "whatsapp"
    call = "call"
    facebook = "facebook"
    instagram = "instagram"
    qr = "qr"
    referral = "referral"
    direct = "direct"


class LeadStatus(StrEnum):
    new = "new"
    contacted = "contacted"
    quoted = "quoted"
    booked = "booked"
    completed = "completed"
    lost = "lost"


class LostReason(StrEnum):
    price = "price"
    no_reply = "no_reply"
    too_far = "too_far"
    not_available = "not_available"
    cancelled = "cancelled"
    spam = "spam"


class ClickType(StrEnum):
    view = "view"
    whatsapp = "whatsapp"
    call = "call"
    book = "book"


def _one_of(column: str, values: type[StrEnum]) -> CheckConstraint:
    listed = ", ".join(f"'{v}'" for v in values)
    return CheckConstraint(f"{column} IN ({listed})", name=column)


# Read out over the phone and typed from a chat, so no 0, O, 1, I or L.
_CODE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def new_code() -> str:
    return "".join(secrets.choice(_CODE_LETTERS) for _ in range(6))


class Campaign(IdMixin, TimestampMixin, Base):
    """One ad with its own short code, so results can be compared ad by ad."""

    __tablename__ = "campaigns"
    __table_args__ = (
        _one_of("channel", Channel),
        CheckConstraint("starts_on <= ends_on", name="starts_before_ends"),
        CheckConstraint("budget_cents >= 0 AND spend_cents >= 0", name="money_not_negative"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    channel: Mapped[str] = mapped_column(String(16))
    code: Mapped[str] = mapped_column(String(12), unique=True, default=new_code)
    starts_on: Mapped[date]
    ends_on: Mapped[date]
    budget_cents: Mapped[int] = mapped_column(default=0, server_default="0")
    spend_cents: Mapped[int] = mapped_column(default=0, server_default="0")

    business: Mapped[Business] = relationship(lazy="raise")


class ClickEvent(Base):
    """Append-only. A click is not a booking, and it says nothing about who clicked."""

    __tablename__ = "click_events"
    __table_args__ = (
        _one_of("type", ClickType),
        Index("ix_click_events_business_id_at", "business_id", "at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    at: Mapped[datetime] = mapped_column(server_default=func.now())
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id"))
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("campaigns.id"), index=True)
    type: Mapped[str] = mapped_column(String(16))


class Lead(IdMixin, TimestampMixin, Base):
    """A customer enquiry for one business."""

    __tablename__ = "leads"
    __table_args__ = (
        _one_of("source", LeadSource),
        _one_of("status", LeadStatus),
        _one_of("lost_reason", LostReason),
        CheckConstraint("(status = 'lost') = (lost_reason IS NOT NULL)", name="lost_has_reason"),
        CheckConstraint(r"customer_phone ~ '^\+[1-9][0-9]{6,14}$'", name="phone_e164"),
        Index("ix_leads_business_id_phone", "business_id", "customer_phone"),
        Index("ix_leads_business_id_status", "business_id", "status"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id"))
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("campaigns.id"), index=True)
    source: Mapped[str] = mapped_column(String(16))
    customer_name: Mapped[str] = mapped_column(String(120))
    customer_phone: Mapped[str] = mapped_column(String(16))
    # What they need, in the owner's or the customer's words.
    wants: Mapped[str] = mapped_column(String(300), default="", server_default="")
    status: Mapped[str] = mapped_column(String(16))
    lost_reason: Mapped[str | None] = mapped_column(String(16))
    last_contact_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # When the customer started waiting for an answer. Empty if the owner added the lead.
    waiting_since: Mapped[datetime | None]
    answered_at: Mapped[datetime | None]

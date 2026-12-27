"""Campaigns, clicks and customer leads. A lead is a customer. See prospect.py for businesses."""

import secrets
import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IdMixin, TimestampMixin
from app.models.business import Business, Photo


class Channel(StrEnum):
    """Where a campaign runs. Each value is also a LeadSource."""

    facebook = "facebook"
    instagram = "instagram"
    qr = "qr"
    referral = "referral"
    whatsapp = "whatsapp"  # a link shared in a WhatsApp group or status


class CampaignKind(StrEnum):
    ad = "ad"  # paid
    post = "post"  # free, on the business's own page
    link = "link"  # the owner's own link, which always works. See services/links.py


class Theme(StrEnum):
    problem = "problem"
    finished_job = "finished_job"
    offer = "offer"
    team = "team"
    tip = "tip"


class CampaignStatus(StrEnum):
    """Whether an approved one is planned, running or over follows from its dates."""

    draft = "draft"
    sent = "sent"  # waiting for the owner
    changes = "changes"  # the owner wants something changed
    approved = "approved"
    stopped = "stopped"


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
    """One ad or post with its own short code, so results can be compared one by one."""

    __tablename__ = "campaigns"
    __table_args__ = (
        _one_of("channel", Channel),
        CheckConstraint("starts_on <= ends_on", name="starts_before_ends"),
        CheckConstraint("budget_cents >= 0", name="money_not_negative"),
        CheckConstraint("kind = 'ad' OR budget_cents = 0", name="posts_are_free"),
        CheckConstraint("status <> 'approved' OR approved_at IS NOT NULL", name="approval_dated"),
        CheckConstraint("(status = 'stopped') = (stopped_on IS NOT NULL)", name="stop_dated"),
        _one_of("kind", CampaignKind),
        _one_of("theme", Theme),
        _one_of("status", CampaignStatus),
        Index(
            "uq_campaigns_own_link",
            "business_id",
            "channel",
            unique=True,
            postgresql_where=text("kind = 'link'"),
        ),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    channel: Mapped[str] = mapped_column(String(16))
    code: Mapped[str] = mapped_column(String(12), unique=True, default=new_code)
    starts_on: Mapped[date]
    ends_on: Mapped[date]
    budget_cents: Mapped[int] = mapped_column(default=0, server_default="0")
    kind: Mapped[str] = mapped_column(String(16), default="ad", server_default="ad")
    theme: Mapped[str] = mapped_column(String(16), default="problem", server_default="problem")
    message: Mapped[str] = mapped_column(String(600), default="", server_default="")
    photo_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("photos.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[str] = mapped_column(String(16), default="draft", server_default="draft")
    sent_at: Mapped[datetime | None]
    # The owner agreed to this text, budget and these dates. Emptied by every edit.
    approved_at: Mapped[datetime | None]
    # It costs nothing after this day, even if its dates say otherwise.
    stopped_on: Mapped[date | None]
    owner_note: Mapped[str] = mapped_column(String(300), default="", server_default="")

    business: Mapped[Business] = relationship(lazy="raise")
    photo: Mapped[Photo | None] = relationship(lazy="raise")


class CampaignFigures(Base):
    """What Meta reports for one ad in one month. We copy it from Ads Manager by hand."""

    __tablename__ = "campaign_figures"
    __table_args__ = (
        CheckConstraint("extract(day FROM month) = 1", name="first_of_month"),
        CheckConstraint(
            "spend_cents >= 0 AND reach >= 0 AND link_clicks >= 0", name="not_negative"
        ),
    )

    campaign_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("campaigns.id"), primary_key=True)
    month: Mapped[date] = mapped_column(primary_key=True)
    spend_cents: Mapped[int]
    # Empty when Meta does not show it. Reach of two ads cannot be added up: people overlap.
    reach: Mapped[int | None]
    link_clicks: Mapped[int | None]


class Report(IdMixin, TimestampMixin, Base):
    """Our words for one business and month. The numbers always come from the records."""

    __tablename__ = "reports"
    __table_args__ = (
        UniqueConstraint("business_id", "month"),
        CheckConstraint("extract(day FROM month) = 1", name="first_of_month"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id"))
    month: Mapped[date]
    worked: Mapped[str] = mapped_column(String(300))
    next_change: Mapped[str] = mapped_column(String(300))
    published_at: Mapped[datetime | None]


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

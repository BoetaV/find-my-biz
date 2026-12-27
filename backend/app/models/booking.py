import secrets
import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, column, func, text
from sqlalchemy.dialects.postgresql import TSTZRANGE, ExcludeConstraint, Range
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IdMixin, TimestampMixin
from app.models.business import Business


class BookingStatus(StrEnum):
    requested = "requested"
    confirmed = "confirmed"
    completed = "completed"
    declined = "declined"
    cancelled = "cancelled"
    no_show = "no_show"


# No 0, O, 1, I or L, because people read these out over the phone.
_REFERENCE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def new_reference() -> str:
    return "".join(secrets.choice(_REFERENCE_LETTERS) for _ in range(8))


class Booking(IdMixin, TimestampMixin, Base):
    __tablename__ = "bookings"
    __table_args__ = (
        # The guard against double booking. Checks in the application are only for nicer messages.
        ExcludeConstraint(
            (column("business_id"), "="),
            (column("lane"), "="),
            (column("during"), "&&"),
            where=text("status IN ('requested', 'confirmed')"),
            using="gist",
            name="ex_bookings_no_overlap",
            # Checked at once, unless the booking service is moving bookings between lanes.
            deferrable=True,
            initially="IMMEDIATE",
        ),
        CheckConstraint(
            "status IN ('requested', 'confirmed', 'completed', 'declined', 'cancelled', 'no_show')",
            name="status",
        ),
        CheckConstraint(
            "NOT isempty(during) AND lower(during) IS NOT NULL AND upper(during) IS NOT NULL",
            name="during_bounded",
        ),
        CheckConstraint("lane >= 1", name="lane_positive"),
        CheckConstraint(r"customer_phone ~ '^\+[1-9][0-9]{6,14}$'", name="phone_e164"),
        Index("ix_bookings_business_id_starts", "business_id", func.lower(column("during"))),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id"))
    # The service can change later, so what the customer agreed to is copied here.
    service_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("services.id", ondelete="SET NULL"), index=True
    )
    service_name: Mapped[str] = mapped_column(String(80))
    price_type: Mapped[str] = mapped_column(String(8))
    price_cents: Mapped[int | None]
    per_hour: Mapped[bool] = mapped_column(default=False, server_default="false")
    callout_fee_cents: Mapped[int | None]

    reference: Mapped[str] = mapped_column(String(8), unique=True, default=new_reference)
    # Lets the customer see and cancel this one booking without an account. Never log it.
    manage_token: Mapped[str] = mapped_column(
        String(64), unique=True, default=lambda: secrets.token_urlsafe(32)
    )
    customer_name: Mapped[str] = mapped_column(String(120))
    customer_phone: Mapped[str] = mapped_column(String(16))
    customer_email: Mapped[str | None] = mapped_column(String(254))
    suburb: Mapped[str] = mapped_column(String(120))
    details: Mapped[str] = mapped_column(String(1000), default="", server_default="")
    during: Mapped[Range[datetime]] = mapped_column(TSTZRANGE)
    # A business that helps several customers at once has that many lanes. Two bookings in one
    # lane never overlap. Lanes are only for counting: they are not a chair or a person.
    lane: Mapped[int] = mapped_column(default=1, server_default="1")
    status: Mapped[str] = mapped_column(
        String(16), default=BookingStatus.requested, server_default="requested"
    )
    status_note: Mapped[str | None] = mapped_column(String(500))
    source: Mapped[str] = mapped_column(String(32), server_default="booking_form")
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("campaigns.id"), index=True)
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("leads.id", ondelete="SET NULL"), index=True
    )

    business: Mapped[Business] = relationship(lazy="raise")

    @property
    def starts_at(self) -> datetime:
        assert self.during.lower is not None  # noqa: S101  # the database guarantees it
        return self.during.lower

    @property
    def ends_at(self) -> datetime:
        assert self.during.upper is not None  # noqa: S101
        return self.during.upper


class TimeOff(IdMixin, Base):
    __tablename__ = "time_off"
    __table_args__ = (CheckConstraint("starts_at < ends_at", name="starts_before_ends"),)

    business_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    starts_at: Mapped[datetime]
    ends_at: Mapped[datetime]


class Job(IdMixin, Base):
    """Work for the worker container. It holds ids only, never personal details."""

    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("status IN ('queued', 'done', 'failed')", name="status"),
        CheckConstraint(
            "num_nonnulls(booking_id, lead_id, campaign_id, report_id, invoice_id, user_id) = 1",
            name="one_subject",
        ),
        Index("ix_jobs_due", "run_at", postgresql_where=text("status = 'queued'")),
    )

    kind: Mapped[str] = mapped_column(String(40))
    booking_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"), index=True
    )
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"), index=True
    )
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("campaigns.id", ondelete="CASCADE"), index=True
    )
    report_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), index=True
    )
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("invoices.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    run_at: Mapped[datetime] = mapped_column(server_default=func.now())
    status: Mapped[str] = mapped_column(String(8), default="queued", server_default="queued")
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    last_error: Mapped[str | None] = mapped_column(String(200))
    finished_at: Mapped[datetime | None]

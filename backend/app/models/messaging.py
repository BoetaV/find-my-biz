import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin


class Consent(IdMixin, Base):
    """What somebody agreed to, in the words they saw. The person is the booking's customer."""

    __tablename__ = "consents"
    __table_args__ = (
        CheckConstraint("channel IN ('whatsapp')", name="channel"),
        CheckConstraint("purpose IN ('booking_messages')", name="purpose"),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"), index=True
    )
    channel: Mapped[str] = mapped_column(String(16))
    # Marketing would need its own consent. This one never covers it.
    purpose: Mapped[str] = mapped_column(String(32))
    wording: Mapped[str] = mapped_column(String(400))
    given_at: Mapped[datetime] = mapped_column(server_default=func.now())
    withdrawn_at: Mapped[datetime | None]


class MessageStatus(StrEnum):
    sending = "sending"
    waiting = "waiting"  # WhatsApp was too busy. The job tries again.
    sent = "sent"
    delivered = "delivered"
    read = "read"
    failed = "failed"
    unknown = "unknown"  # No clear answer. Never sent again, or it could arrive twice.
    skipped = "skipped"  # Over our own monthly limit.


class WhatsappMessage(IdMixin, TimestampMixin, Base):
    """One automatic message. The number is not here: it is on the booking."""

    __tablename__ = "whatsapp_messages"
    __table_args__ = (
        UniqueConstraint("booking_id", "kind"),
        CheckConstraint(
            "status IN ('sending', 'waiting', 'sent', 'delivered', 'read', 'failed', 'unknown',"
            " 'skipped')",
            name="status",
        ),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16))
    # WhatsApp's own id, to match the delivery news that comes later.
    provider_id: Mapped[str | None] = mapped_column(String(200), unique=True)
    error_code: Mapped[int | None]

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Index, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IdMixin, TimestampMixin
from app.models.booking import Booking
from app.models.business import Business


class HiddenFor(StrEnum):
    """The only reasons to hide a review. A low rating is not one of them."""

    abuse = "abuse"
    personal_details = "personal_details"
    fake = "fake"


class Review(IdMixin, TimestampMixin, Base):
    """What a customer says about one completed booking."""

    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating"),
        CheckConstraint("hidden_for IN ('abuse', 'personal_details', 'fake')", name="hidden_for"),
        Index("ix_reviews_business_id_written_at", "business_id", "written_at"),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"), unique=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id"))
    rating: Mapped[int] = mapped_column(SmallInteger)
    text: Mapped[str] = mapped_column(String(600))
    # Moves when the customer changes the review, so nobody answers or judges an older text.
    written_at: Mapped[datetime]
    reply: Mapped[str | None] = mapped_column(String(500))
    # Why the owner asks us to look at it. Reporting does not hide a review.
    report: Mapped[str | None] = mapped_column(String(300))
    # When an admin last decided about this text.
    checked_at: Mapped[datetime | None]
    hidden_for: Mapped[str | None] = mapped_column(String(16))

    booking: Mapped[Booking] = relationship(lazy="raise")
    business: Mapped[Business] = relationship(lazy="raise")

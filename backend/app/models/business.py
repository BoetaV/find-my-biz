import uuid
from datetime import date, datetime, time
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Index,
    String,
    Table,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IdMixin, TimestampMixin
from app.models.catalog import Place, Trade
from app.models.user import User


class BusinessStatus(StrEnum):
    draft = "draft"
    pending = "pending"
    active = "active"
    suspended = "suspended"


class PriceType(StrEnum):
    fixed = "fixed"
    starting = "from"
    quote = "quote"


class PhotoKind(StrEnum):
    """Only `work` stands under "Photos of our work". The others say nothing about jobs done."""

    work = "work"
    logo = "logo"
    flyer = "flyer"  # a price list or advert
    service = "service"  # what a service is about, such as a picture of an aircon


class RegistrationType(StrEnum):
    electrical = "electrical"
    plumbing = "plumbing"
    gas = "gas"
    home_builder = "home_builder"


class VerificationStatus(StrEnum):
    pending = "pending"
    verified = "verified"
    rejected = "rejected"


class SecondTradeStatus(StrEnum):
    pending = "pending"
    approved = "approved"
    refused = "refused"


# The main trade, and the second one once an admin has approved it. Search uses only these.
business_trades = Table(
    "business_trades",
    Base.metadata,
    Column("business_id", ForeignKey("businesses.id", ondelete="CASCADE"), primary_key=True),
    Column("trade_id", ForeignKey("trades.id"), primary_key=True, index=True),
)

service_areas = Table(
    "service_areas",
    Base.metadata,
    Column("business_id", ForeignKey("businesses.id", ondelete="CASCADE"), primary_key=True),
    Column("place_id", ForeignKey("places.id"), primary_key=True, index=True),
)


class Service(IdMixin, Base):
    __tablename__ = "services"
    __table_args__ = (
        CheckConstraint("price_type IN ('fixed', 'from', 'quote')", name="price_type"),
        CheckConstraint("(price_type = 'quote') = (price_cents IS NULL)", name="price_given"),
        CheckConstraint("price_cents > 0", name="price_positive"),
        CheckConstraint("NOT per_hour OR price_type <> 'quote'", name="per_hour_has_price"),
        CheckConstraint("callout_fee_cents >= 0", name="callout_fee_not_negative"),
        CheckConstraint("duration_minutes BETWEEN 15 AND 720", name="duration_minutes"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    # The job in the list of the trade. None for a service that the owner named themselves.
    trade_service_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("trade_services.id"), index=True
    )
    name: Mapped[str] = mapped_column(String(80))
    price_type: Mapped[str] = mapped_column(String(8))
    price_cents: Mapped[int | None]
    # The price is for one hour of work, not for the whole job.
    per_hour: Mapped[bool] = mapped_column(default=False, server_default="false")
    callout_fee_cents: Mapped[int | None]
    duration_minutes: Mapped[int] = mapped_column(default=60, server_default="60")
    position: Mapped[int]
    # Shown large at the top of the page. At most one for each business.
    featured: Mapped[bool] = mapped_column(default=False, server_default="false")
    photo_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("photos.id", ondelete="SET NULL"), index=True
    )

    photo: Mapped["Photo | None"] = relationship(lazy="selectin")


class AvailabilityRule(IdMixin, Base):
    """Opening hours in local time. Weekday 0 is Monday. No row means closed."""

    __tablename__ = "availability_rules"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday"),
        CheckConstraint("opens < closes", name="opens_before_closes"),
        UniqueConstraint("business_id", "weekday"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"))
    weekday: Mapped[int]
    opens: Mapped[time]
    closes: Mapped[time]


class Photo(IdMixin, TimestampMixin, Base):
    __tablename__ = "photos"
    __table_args__ = (
        CheckConstraint("kind IN ('work', 'logo', 'flyer', 'service')", name="kind"),
        # One logo and one price list for each business.
        Index(
            "uq_photos_business_id_kind",
            "business_id",
            "kind",
            unique=True,
            postgresql_where=text("kind IN ('logo', 'flyer')"),
        ),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    width: Mapped[int]
    height: Mapped[int]
    kind: Mapped[str] = mapped_column(String(16), default="work", server_default="work")


class Verification(IdMixin, TimestampMixin, Base):
    """A registration number the owner gave us, and the result of our check on the register."""

    __tablename__ = "verifications"
    __table_args__ = (
        CheckConstraint("type IN ('electrical', 'plumbing', 'gas', 'home_builder')", name="type"),
        CheckConstraint("status IN ('pending', 'verified', 'rejected')", name="status"),
        CheckConstraint(
            "status <> 'verified' OR (expires_on IS NOT NULL AND checked_at IS NOT NULL)",
            name="verified_has_check",
        ),
        UniqueConstraint("business_id", "type"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(16))
    registration_number: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    expires_on: Mapped[date | None]
    checked_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    checked_at: Mapped[datetime | None]


class Business(IdMixin, TimestampMixin, Base):
    __tablename__ = "businesses"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'pending', 'active', 'suspended')", name="status"),
        CheckConstraint("bookings_at_once BETWEEN 1 AND 50", name="bookings_at_once"),
        CheckConstraint(
            "second_trade_status IN ('pending', 'approved', 'refused')", name="second_trade_status"
        ),
        CheckConstraint(
            "(second_trade_id IS NULL) = (second_trade_status IS NULL)", name="second_trade_given"
        ),
        CheckConstraint("second_trade_id <> main_trade_id", name="second_trade_differs"),
    )

    # One business per owner for now, which keeps tenancy scoping simple.
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(600), default="", server_default="")
    status: Mapped[str] = mapped_column(
        String(16), default=BusinessStatus.draft, server_default="draft", index=True
    )
    # What the admin told the owner when sending back or suspending the listing.
    review_note: Mapped[str | None] = mapped_column(String(500))
    approved_at: Mapped[datetime | None]
    whatsapp_phone: Mapped[str | None] = mapped_column(String(16))
    main_trade_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trades.id"))
    # A second trade counts only after an admin has approved it.
    second_trade_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("trades.id"))
    second_trade_status: Mapped[str | None] = mapped_column(String(16))
    # Whether customers can ask for a job that is not in the list of services.
    other_jobs: Mapped[bool] = mapped_column(default=True, server_default="true")
    # How many customers can be helped at the same time: chairs, teams or vehicles.
    bookings_at_once: Mapped[int] = mapped_column(default=1, server_default="1")
    is_demo: Mapped[bool] = mapped_column(default=False, server_default="false")

    owner: Mapped[User] = relationship(lazy="raise")
    main_trade: Mapped[Trade] = relationship(lazy="selectin", foreign_keys=[main_trade_id])
    second_trade: Mapped[Trade | None] = relationship(
        lazy="selectin", foreign_keys=[second_trade_id]
    )
    trades: Mapped[list[Trade]] = relationship(
        secondary=business_trades, lazy="selectin", order_by=Trade.name
    )
    areas: Mapped[list[Place]] = relationship(
        secondary=service_areas, lazy="selectin", order_by=Place.name
    )
    services: Mapped[list[Service]] = relationship(
        lazy="selectin", cascade="all, delete-orphan", order_by=Service.position
    )
    hours: Mapped[list[AvailabilityRule]] = relationship(
        lazy="selectin", cascade="all, delete-orphan", order_by=AvailabilityRule.weekday
    )
    # Photos of their own jobs. The logo, price list and pictures of services are not among them.
    photos: Mapped[list[Photo]] = relationship(
        lazy="selectin",
        cascade="all, delete-orphan",
        order_by=Photo.created_at,
        primaryjoin=lambda: (Photo.business_id == Business.id) & (Photo.kind == PhotoKind.work),
    )
    logo: Mapped[Photo | None] = relationship(
        lazy="selectin",
        viewonly=True,
        primaryjoin=lambda: (Photo.business_id == Business.id) & (Photo.kind == PhotoKind.logo),
    )
    flyer: Mapped[Photo | None] = relationship(
        lazy="selectin",
        viewonly=True,
        primaryjoin=lambda: (Photo.business_id == Business.id) & (Photo.kind == PhotoKind.flyer),
    )
    registrations: Mapped[list[Verification]] = relationship(
        lazy="selectin", cascade="all, delete-orphan", order_by=Verification.type
    )

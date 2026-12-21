import uuid
from enum import StrEnum

from sqlalchemy import CheckConstraint, Column, ForeignKey, String, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IdMixin, TimestampMixin
from app.models.catalog import Place, Trade


class BusinessStatus(StrEnum):
    draft = "draft"
    pending = "pending"
    active = "active"
    suspended = "suspended"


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


class Business(IdMixin, TimestampMixin, Base):
    __tablename__ = "businesses"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'pending', 'active', 'suspended')", name="status"),
    )

    # One business per owner for now, which keeps tenancy scoping simple.
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(
        String(16), default=BusinessStatus.draft, server_default="draft", index=True
    )
    whatsapp_phone: Mapped[str | None] = mapped_column(String(16))
    is_demo: Mapped[bool] = mapped_column(default=False, server_default="false")
    trades: Mapped[list[Trade]] = relationship(secondary=business_trades, lazy="selectin")
    areas: Mapped[list[Place]] = relationship(secondary=service_areas, lazy="selectin")

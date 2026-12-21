import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IdMixin


class TradeCategory(IdMixin, Base):
    __tablename__ = "trade_categories"

    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    position: Mapped[int]
    trades: Mapped[list["Trade"]] = relationship(
        back_populates="category", order_by="Trade.position"
    )


class Trade(IdMixin, Base):
    __tablename__ = "trades"

    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trade_categories.id"), index=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    position: Mapped[int]
    is_active: Mapped[bool] = mapped_column(default=True, server_default="true")
    category: Mapped[TradeCategory] = relationship(back_populates="trades")
    services: Mapped[list["TradeService"]] = relationship(order_by="TradeService.position")


class TradeService(IdMixin, Base):
    """One job in the list of a trade, with one name for every business, so people can find it."""

    __tablename__ = "trade_services"
    __table_args__ = (UniqueConstraint("trade_id", "slug"),)

    trade_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trades.id"))
    slug: Mapped[str] = mapped_column(String(80))
    name: Mapped[str] = mapped_column(String(80))
    position: Mapped[int]
    is_active: Mapped[bool] = mapped_column(default=True, server_default="true")


class Place(IdMixin, Base):
    """province > district or metro > town > suburb. Aliases hold former and local names."""

    __tablename__ = "places"
    __table_args__ = (
        CheckConstraint("kind IN ('province', 'district', 'metro', 'town', 'suburb')", name="kind"),
        CheckConstraint("(kind = 'province') = (parent_id IS NULL)", name="parent"),
        UniqueConstraint("parent_id", "name"),
        Index(
            "ix_places_search_text_trgm",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
        ),
    )

    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("places.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    aliases: Mapped[list[str]] = mapped_column(ARRAY(String(120)), server_default="{}")
    # Lower-case name plus aliases, so one index serves old and new names.
    search_text: Mapped[str] = mapped_column(String(600))
    parent: Mapped["Place | None"] = relationship(remote_side="Place.id")

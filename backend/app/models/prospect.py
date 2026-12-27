"""Businesses we would like to sign up. Never mix these with customer leads."""

import uuid
from datetime import date
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IdMixin, TimestampMixin
from app.models.catalog import Place, Trade


class ProspectStage(StrEnum):
    identified = "identified"
    contacted = "contacted"
    interested = "interested"
    demo = "demo"
    signed_up = "signed_up"
    live = "live"
    paying = "paying"
    not_now = "not_now"
    declined = "declined"
    do_not_contact = "do_not_contact"


class ProspectSource(StrEnum):
    """Lawful ways to find a business. Scraped or bought lists have no value here on purpose."""

    referral = "referral"
    walk_in = "walk_in"
    supplier = "supplier"
    chamber = "chamber"
    support_office = "support_office"
    trade_body = "trade_body"
    signage = "signage"
    # Read by a person on the business's own website, page or advert. Not a scraped directory.
    own_page = "own_page"
    came_to_us = "came_to_us"


class ProspectConsent(StrEnum):
    unknown = "unknown"
    asked = "asked"
    given = "given"
    refused = "refused"


OPEN_STAGES = ("identified", "contacted", "interested", "demo", "signed_up", "live")


def _listed(values: type[StrEnum] | tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


class Prospect(IdMixin, TimestampMixin, Base):
    __tablename__ = "prospects"
    __table_args__ = (
        CheckConstraint(f"stage IN ({_listed(ProspectStage)})", name="stage"),
        CheckConstraint(f"source IN ({_listed(ProspectSource)})", name="source"),
        CheckConstraint(f"consent IN ({_listed(ProspectConsent)})", name="consent"),
        CheckConstraint(
            f"stage NOT IN ({_listed(OPEN_STAGES)}) OR next_action_on IS NOT NULL",
            name="open_has_next_action",
        ),
        CheckConstraint("consent <> 'given' OR consent_note <> ''", name="consent_has_proof"),
        CheckConstraint(r"phone ~ '^\+[1-9][0-9]{6,14}$'", name="phone_e164"),
    )

    business_name: Mapped[str] = mapped_column(String(120))
    trade_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trades.id"), index=True)
    town_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("places.id"), index=True)
    contact_name: Mapped[str] = mapped_column(String(120), default="", server_default="")
    # Unique, so "do not contact" also stops the same business from being added again.
    phone: Mapped[str] = mapped_column(String(16), unique=True)
    source: Mapped[str] = mapped_column(String(16))
    found_on: Mapped[date]
    consent: Mapped[str] = mapped_column(String(8), default="unknown", server_default="unknown")
    consent_on: Mapped[date | None]
    # How and when they agreed. Needed before any marketing message.
    consent_note: Mapped[str] = mapped_column(String(300), default="", server_default="")
    follow_up_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    next_action_on: Mapped[date | None] = mapped_column(index=True)
    notes: Mapped[str] = mapped_column(String(1000), default="", server_default="")
    is_busy: Mapped[bool] = mapped_column(default=False, server_default="false")
    no_online_booking: Mapped[bool] = mapped_column(default=False, server_default="false")
    stage: Mapped[str] = mapped_column(String(16), default="identified", index=True)

    trade: Mapped[Trade] = relationship(lazy="joined", innerjoin=True)
    town: Mapped[Place] = relationship(lazy="joined", innerjoin=True)


class SearchMiss(Base):
    """How often people searched for a trade in a place and found nobody. No personal details."""

    __tablename__ = "search_misses"

    day: Mapped[date] = mapped_column(primary_key=True)
    trade_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trades.id"), primary_key=True)
    place_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("places.id"), primary_key=True)
    count: Mapped[int]

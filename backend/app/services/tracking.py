"""Clicks and what they led to. A click, a lead and a booking are counted apart, always."""

import re
import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import local_today
from app.models import (
    Booking,
    BookingStatus,
    Business,
    BusinessStatus,
    Campaign,
    ClickEvent,
    ClickType,
    Lead,
    Place,
    Role,
    SearchMiss,
    Trade,
    User,
)
from app.services import directory
from app.services.businesses import NotFoundError

ATTRIBUTION_DAYS = 7
# A booking counts once the business has accepted it, also when the customer then stays away.
CONFIRMED = (BookingStatus.confirmed, BookingStatus.completed, BookingStatus.no_show)

CLICKS = {"view": "views", "whatsapp": "whatsapp_taps", "book": "booking_opens"}
COUNTED = (*CLICKS.values(), "leads", "bookings")

# Facebook and WhatsApp open every link to make a preview. "Cubot" is a phone, not a robot.
_ROBOT = re.compile(
    r"(?<!cu)bot\b|crawl|spider|slurp|preview|facebookexternalhit|facebookcatalog"
    r"|meta-external|^whatsapp/|^curl|^python",
    re.IGNORECASE,
)


def is_robot(user_agent: str | None) -> bool:
    return not user_agent or bool(_ROBOT.search(user_agent))


def cookie_name(business: Business) -> str:
    """One cookie for each business, so an ad for one never counts for another."""
    return f"ad_{business.id.hex}"


def is_insider(user: User | None, business: Business) -> bool:
    """Owners looking at their own page, and us, are not visitors."""
    return user is not None and (user.role == Role.admin or user.id == business.owner_id)


async def public_business(db: AsyncSession, slug: str) -> Business:
    business: Business | None = await db.scalar(
        select(Business).where(Business.slug == slug, Business.status == BusinessStatus.active)
    )
    if business is None:
        raise NotFoundError
    return business


async def find_campaign(
    db: AsyncSession, business: Business, *codes: str | None
) -> Campaign | None:
    """The campaign for the first code that belongs to this business."""
    for code in codes:
        if code:
            campaign: Campaign | None = await db.scalar(
                select(Campaign).where(
                    Campaign.code == code.strip().upper(), Campaign.business_id == business.id
                )
            )
            if campaign:
                return campaign
    return None


async def record_click(
    db: AsyncSession, business: Business, kind: ClickType, campaign: Campaign | None
) -> None:
    db.add(
        ClickEvent(
            business_id=business.id, campaign_id=campaign.id if campaign else None, type=kind
        )
    )
    await db.commit()


async def record_missed_search(db: AsyncSession, trade_slug: str, place_slug: str) -> None:
    """Count a search, but only if it really finds nobody."""
    try:
        found = await directory.search(db, trade_slug, place_slug, None, limit=1, offset=0)
    except NotFoundError:
        return
    if found.total:
        return
    trade_id = select(Trade.id).where(Trade.slug == trade_slug).scalar_subquery()
    place_id = select(Place.id).where(Place.slug == place_slug).scalar_subquery()
    await db.execute(
        insert(SearchMiss)
        .values(day=local_today(), trade_id=trade_id, place_id=place_id, count=1)
        .on_conflict_do_update(
            index_elements=["day", "trade_id", "place_id"], set_={"count": SearchMiss.count + 1}
        )
    )
    await db.commit()


async def count_by_campaign(
    db: AsyncSession,
    campaign_ids: Sequence[uuid.UUID],
    between: tuple[datetime, datetime] | None = None,
) -> dict[uuid.UUID, dict[str, int]]:
    """Views, WhatsApp taps, leads and confirmed bookings of each campaign, or of one period."""

    def within(at: Any) -> list[Any]:
        return [at >= between[0], at < between[1]] if between else []

    counts = {key: dict.fromkeys(COUNTED, 0) for key in campaign_ids}
    clicks = await db.execute(
        select(ClickEvent.campaign_id, ClickEvent.type, func.count())
        .where(ClickEvent.campaign_id.in_(campaign_ids), *within(ClickEvent.at))
        .group_by(ClickEvent.campaign_id, ClickEvent.type)
    )
    for key, kind, number in clicks:
        if key and (name := CLICKS.get(kind)):
            counts[key][name] = number
    leads = await db.execute(
        select(Lead.campaign_id, func.count())
        .where(Lead.campaign_id.in_(campaign_ids), *within(Lead.created_at))
        .group_by(Lead.campaign_id)
    )
    for key, number in leads:
        if key:
            counts[key]["leads"] = number
    bookings = await db.execute(
        select(Booking.campaign_id, func.count())
        .where(
            Booking.campaign_id.in_(campaign_ids),
            Booking.status.in_(CONFIRMED),
            *within(Booking.created_at),
        )
        .group_by(Booking.campaign_id)
    )
    for key, number in bookings:
        if key:
            counts[key]["bookings"] = number
    return counts

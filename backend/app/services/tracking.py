"""Clicks and campaigns. A click, a lead and a booking are counted apart, always."""

import re
import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.clock import local_today
from app.models import (
    AuditLog,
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
from app.schemas.marketing import CampaignIn, CampaignOut, CampaignPage
from app.services import directory
from app.services.businesses import NotFoundError, RuleError

ATTRIBUTION_DAYS = 7
# A booking counts once the business has accepted it, also when the customer then stays away.
CONFIRMED = (BookingStatus.confirmed, BookingStatus.completed, BookingStatus.no_show)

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
        found = await directory.search(db, trade_slug, place_slug, limit=1, offset=0)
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
    db: AsyncSession, campaign_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, dict[str, int]]:
    """Views, WhatsApp taps, leads and confirmed bookings of each campaign so far."""
    counts = {
        key: {"views": 0, "whatsapp_taps": 0, "leads": 0, "bookings": 0} for key in campaign_ids
    }
    clicks = await db.execute(
        select(ClickEvent.campaign_id, ClickEvent.type, func.count())
        .where(ClickEvent.campaign_id.in_(campaign_ids))
        .group_by(ClickEvent.campaign_id, ClickEvent.type)
    )
    for key, kind, number in clicks:
        if key and (name := {"view": "views", "whatsapp": "whatsapp_taps"}.get(kind)):
            counts[key][name] = number
    leads = await db.execute(
        select(Lead.campaign_id, func.count())
        .where(Lead.campaign_id.in_(campaign_ids))
        .group_by(Lead.campaign_id)
    )
    for key, number in leads:
        if key:
            counts[key]["leads"] = number
    bookings = await db.execute(
        select(Booking.campaign_id, func.count())
        .where(Booking.campaign_id.in_(campaign_ids), Booking.status.in_(CONFIRMED))
        .group_by(Booking.campaign_id)
    )
    for key, number in bookings:
        if key:
            counts[key]["bookings"] = number
    return counts


# --- Campaigns (admin) ---


def _log(db: AsyncSession, admin: User, action: str, campaign: Campaign, **detail: Any) -> None:
    db.add(
        AuditLog(
            actor_id=admin.id,
            action=action,
            entity_type="campaign",
            entity_id=str(campaign.id),
            detail=detail,
        )
    )


async def _campaigns_out(db: AsyncSession, rows: Sequence[Campaign]) -> list[CampaignOut]:
    counts = await count_by_campaign(db, [c.id for c in rows])
    fields = set(CampaignOut.model_fields) & set(Campaign.__table__.columns.keys())
    result = []
    for row in rows:
        bookings = counts[row.id]["bookings"]
        result.append(
            CampaignOut.model_validate(
                {
                    **{field: getattr(row, field) for field in fields},
                    **counts[row.id],
                    "business_name": row.business.name,
                    "business_slug": row.business.slug,
                    # Whole cents, rounded half up, without floats.
                    "cost_per_booking_cents": (
                        (2 * row.spend_cents + bookings) // (2 * bookings) if bookings else None
                    ),
                }
            )
        )
    return result


async def list_campaigns(db: AsyncSession, limit: int, offset: int) -> CampaignPage:
    total = await db.scalar(select(func.count()).select_from(Campaign)) or 0
    rows = await db.scalars(
        select(Campaign)
        .options(joinedload(Campaign.business))
        .order_by(Campaign.starts_on.desc(), Campaign.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return CampaignPage(total=total, items=await _campaigns_out(db, rows.all()))


async def _campaign(db: AsyncSession, campaign_id: uuid.UUID) -> Campaign:
    campaign: Campaign | None = await db.scalar(
        select(Campaign)
        .options(joinedload(Campaign.business))
        .where(Campaign.id == campaign_id)
        .with_for_update(of=Campaign)
    )
    if campaign is None:
        raise NotFoundError
    return campaign


async def create_campaign(db: AsyncSession, admin: User, data: CampaignIn) -> CampaignOut:
    business = await db.get(Business, data.business_id)
    if business is None:
        raise NotFoundError
    if business.status != BusinessStatus.active:
        raise RuleError("Only a live business can have a campaign")
    campaign = Campaign(id=uuid.uuid4(), **data.model_dump())
    db.add(campaign)
    await db.flush()
    _log(db, admin, "campaign.created", campaign, budget_cents=campaign.budget_cents)
    await db.commit()
    return (await _campaigns_out(db, [await _campaign(db, campaign.id)]))[0]


async def record_spend(
    db: AsyncSession, admin: User, campaign_id: uuid.UUID, spend_cents: int
) -> CampaignOut:
    campaign = await _campaign(db, campaign_id)
    _log(db, admin, "campaign.spend", campaign, old=campaign.spend_cents, new=spend_cents)
    campaign.spend_cents = spend_cents
    await db.commit()
    return (await _campaigns_out(db, [campaign]))[0]

"""Ads and posts. The owner approves each one, in writing, before it runs."""

import uuid
from collections.abc import Sequence
from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.clock import local_today, month_start, next_month, utc_now
from app.core.text import rand
from app.models import (
    AuditLog,
    Business,
    BusinessStatus,
    Campaign,
    CampaignFigures,
    CampaignKind,
    CampaignStatus,
    Job,
    Photo,
    PhotoKind,
    User,
)
from app.schemas.promotion import (
    AnswerIn,
    CalendarItem,
    CampaignEdit,
    CampaignIn,
    CampaignOut,
    CampaignPage,
    CampaignState,
    FiguresIn,
    FiguresOut,
    OwnerCampaignOut,
)
from app.services import billing, tracking
from app.services.ad_money import balance, months_run, refuse_if_overdue, state_of
from app.services.businesses import NotFoundError, RuleError

S = CampaignStatus
# A week can cross into the next month, by up to six days.
_WEEK = timedelta(days=6)
# The owner's own links need no approval, dates or money, so they are not in these lists.
_ads = Campaign.kind != CampaignKind.link
_loaded = (joinedload(Campaign.business), joinedload(Campaign.photo))


def _can_edit(campaign: Campaign) -> bool:
    """Once it runs, a change needs a new ad with its own code. Otherwise results get mixed."""
    return state_of(campaign) in (
        CampaignState.draft,
        CampaignState.sent,
        CampaignState.changes,
        CampaignState.planned,
    )


def cost_per_booking(spend_cents: int, bookings: int) -> int | None:
    """Whole cents, rounded half up, without floats."""
    return (2 * spend_cents + bookings) // (2 * bookings) if bookings else None


def _log(db: AsyncSession, user: User, action: str, campaign: Campaign, **detail: Any) -> None:
    db.add(
        AuditLog(
            actor_id=user.id,
            action=action,
            entity_type="campaign",
            entity_id=str(campaign.id),
            detail=detail,
        )
    )


def _content(campaign: Campaign) -> dict[str, Any]:
    """What an approval covers, kept in the log word for word."""
    return {
        "name": campaign.name,
        "kind": campaign.kind,
        "channel": campaign.channel,
        "message": campaign.message,
        "photo_id": str(campaign.photo_id) if campaign.photo_id else None,
        "starts_on": str(campaign.starts_on),
        "ends_on": str(campaign.ends_on),
        "budget_cents": campaign.budget_cents,
    }


def _owner_out(row: Campaign, spend_cents: int) -> OwnerCampaignOut:
    fields = set(OwnerCampaignOut.model_fields) - {"state", "spend_cents"}
    return OwnerCampaignOut.model_validate(
        {
            **{field: getattr(row, field) for field in fields},
            "state": state_of(row),
            "spend_cents": spend_cents,
        }
    )


async def _admin_out(db: AsyncSession, rows: Sequence[Campaign]) -> list[CampaignOut]:
    ids = [row.id for row in rows]
    counts = await tracking.count_by_campaign(db, ids)
    figures: dict[uuid.UUID, list[FiguresOut]] = {key: [] for key in ids}
    found = await db.scalars(
        select(CampaignFigures)
        .where(CampaignFigures.campaign_id.in_(ids))
        .order_by(CampaignFigures.month)
        .execution_options(populate_existing=True)
    )
    for row in found:
        figures[row.campaign_id].append(FiguresOut.model_validate(row))
    result = []
    for campaign in rows:
        spend = sum(f.spend_cents for f in figures[campaign.id])
        result.append(
            CampaignOut(
                **dict(_owner_out(campaign, spend)),
                **counts[campaign.id],
                code=campaign.code,
                business_id=campaign.business_id,
                business_name=campaign.business.name,
                business_slug=campaign.business.slug,
                is_demo=campaign.business.is_demo,
                can_edit=_can_edit(campaign),
                figures=figures[campaign.id],
                months=months_run(campaign),
                cost_per_booking_cents=cost_per_booking(spend, counts[campaign.id]["bookings"]),
            )
        )
    return result


async def get(db: AsyncSession, campaign_id: uuid.UUID) -> CampaignOut:
    fresh = await db.scalar(
        select(Campaign)
        .options(*_loaded)
        .where(Campaign.id == campaign_id, _ads)
        .execution_options(populate_existing=True)
    )
    if fresh is None:
        raise NotFoundError
    return (await _admin_out(db, [fresh]))[0]


async def _locked(
    db: AsyncSession, campaign_id: uuid.UUID, business: Business | None = None
) -> Campaign:
    query = select(Campaign).options(*_loaded).where(Campaign.id == campaign_id, _ads)
    if business:
        query = query.where(Campaign.business_id == business.id)
    campaign: Campaign | None = await db.scalar(
        query.with_for_update(of=Campaign).execution_options(populate_existing=True)
    )
    if campaign is None:
        raise NotFoundError
    return campaign


# --- Admin ---


async def list_campaigns(
    db: AsyncSession,
    status: CampaignStatus | None,
    business_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> CampaignPage:
    where = [_ads]
    if status:
        where.append(Campaign.status == status)
    if business_id:
        where.append(Campaign.business_id == business_id)
    total = await db.scalar(select(func.count()).select_from(Campaign).where(*where)) or 0
    rows = await db.scalars(
        select(Campaign)
        .options(*_loaded)
        .where(*where)
        .order_by(Campaign.starts_on.desc(), Campaign.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return CampaignPage(total=total, items=await _admin_out(db, rows.all()))


async def _check_photo(db: AsyncSession, business_id: uuid.UUID, data: CampaignEdit) -> None:
    """Only the business's own photos: never a stock photo passed off as their work."""
    if data.photo_id and not await db.scalar(
        select(Photo.id).where(
            Photo.id == data.photo_id,
            Photo.business_id == business_id,
            Photo.kind == PhotoKind.work,
        )
    ):
        raise RuleError("Choose one of this business's own photos")


async def create(db: AsyncSession, admin: User, data: CampaignIn) -> CampaignOut:
    business = await db.get(Business, data.business_id)
    if business is None:
        raise NotFoundError
    if business.status != BusinessStatus.active:
        raise RuleError("Only a live business can have a campaign")
    await _check_photo(db, business.id, data)
    campaign = Campaign(id=uuid.uuid4(), **data.model_dump())
    db.add(campaign)
    await db.flush()
    _log(db, admin, "campaign.created", campaign, **_content(campaign))
    await db.commit()
    return await get(db, campaign.id)


async def edit(
    db: AsyncSession, admin: User, campaign_id: uuid.UUID, data: CampaignEdit
) -> CampaignOut:
    campaign = await _locked(db, campaign_id)
    if not _can_edit(campaign):
        raise RuleError("This one has run or was stopped. Make a new one instead")
    await _check_photo(db, campaign.business_id, data)
    for field, value in data.model_dump().items():
        setattr(campaign, field, value)
    # Whatever was agreed before is not what this says now. The owner's note stays to work from.
    campaign.status = S.draft
    campaign.sent_at = campaign.approved_at = None
    _log(db, admin, "campaign.edited", campaign, **_content(campaign))
    await db.commit()
    return await get(db, campaign_id)


async def send(db: AsyncSession, admin: User, campaign_id: uuid.UUID) -> CampaignOut:
    campaign = await _locked(db, campaign_id)
    if campaign.status != S.draft:
        raise RuleError("Only a draft can be sent to the owner")
    if campaign.business.status != BusinessStatus.active:
        raise RuleError("Only a live business can have a campaign")
    if not campaign.message:
        raise RuleError("Write the text first, so the owner knows what they approve")
    if campaign.kind == CampaignKind.ad and not campaign.budget_cents:
        raise RuleError("Give the ad a budget first")
    if campaign.ends_on < local_today():
        raise RuleError("The last day has passed. Choose new dates first")
    await billing.lock(db, campaign.business_id)  # so two ads never share the same money
    await refuse_if_overdue(
        db, campaign.business_id, "This business has an overdue invoice, so nothing new goes out"
    )
    free = (await balance(db, campaign.business_id)).available_cents
    if campaign.kind == CampaignKind.ad and campaign.budget_cents > free:
        raise RuleError(
            f"The budget is {rand(campaign.budget_cents)}, but this business has "
            f"{rand(max(0, free))} paid in and free for ads"
        )
    campaign.status, campaign.sent_at, campaign.owner_note = S.sent, utc_now(), ""
    _log(db, admin, "campaign.sent", campaign)
    db.add(Job(kind="owner_approve_ad", campaign_id=campaign.id))
    await db.commit()
    return await get(db, campaign_id)


async def stop(db: AsyncSession, admin: User, campaign_id: uuid.UUID) -> CampaignOut:
    campaign = await _locked(db, campaign_id)
    if state_of(campaign) in (CampaignState.stopped, CampaignState.ended):
        raise RuleError("This one is already over")
    _log(db, admin, "campaign.stopped", campaign, old=campaign.status)
    campaign.status, campaign.stopped_on = S.stopped, local_today()
    await db.commit()
    return await get(db, campaign_id)


async def save_figures(
    db: AsyncSession, admin: User, campaign_id: uuid.UUID, data: FiguresIn
) -> CampaignOut:
    campaign = await _locked(db, campaign_id)
    if campaign.approved_at is None:
        raise RuleError("The owner has not approved this one, so it cannot have run")
    month = month_start(data.month)
    if month not in months_run(campaign):
        raise RuleError("It did not run in that month")
    if campaign.kind == CampaignKind.post and data.spend_cents:
        raise RuleError("A post is free. Make an ad to spend money")
    values = data.model_dump(exclude={"month"})
    row = await db.get(CampaignFigures, (campaign.id, month))
    old = {field: getattr(row, field) for field in values} if row else None
    if row is None:
        db.add(CampaignFigures(campaign_id=campaign.id, month=month, **values))
    else:
        for field, value in values.items():
            setattr(row, field, value)
    _log(db, admin, "campaign.figures", campaign, month=str(month), old=old, new=values)
    await db.commit()
    return await get(db, campaign_id)


async def calendar(db: AsyncSession, month: date | None) -> list[CalendarItem]:
    """Everything planned or running in the weeks that touch a month."""
    first = month_start(month or local_today())
    rows = await db.scalars(
        select(Campaign)
        .options(joinedload(Campaign.business))
        .where(
            Campaign.starts_on < next_month(first) + _WEEK,
            Campaign.ends_on >= first - _WEEK,
            Campaign.status != S.stopped,
            _ads,
        )
        .order_by(Campaign.starts_on, Campaign.name)
        .limit(1000)
    )
    fields = set(CalendarItem.model_fields) - {"business_name", "is_demo", "state"}
    return [
        CalendarItem.model_validate(
            {
                **{field: getattr(row, field) for field in fields},
                "business_name": row.business.name,
                "is_demo": row.business.is_demo,
                "state": state_of(row),
            }
        )
        for row in rows
    ]


# --- Owner ---


async def list_for_owner(db: AsyncSession, business: Business) -> list[OwnerCampaignOut]:
    """Everything they were asked to approve. Drafts are ours until we send them."""
    rows = await db.scalars(
        select(Campaign)
        .options(joinedload(Campaign.photo))
        .where(
            Campaign.business_id == business.id,
            _ads,
            or_(Campaign.sent_at.is_not(None), Campaign.approved_at.is_not(None)),
        )
        .order_by((Campaign.status == S.sent).desc(), Campaign.starts_on.desc())
        .limit(100)
    )
    ads = rows.all()
    totals = await db.execute(
        select(CampaignFigures.campaign_id, func.sum(CampaignFigures.spend_cents))
        .where(CampaignFigures.campaign_id.in_([ad.id for ad in ads]))
        .group_by(CampaignFigures.campaign_id)
    )
    spend = {key: int(total) for key, total in totals}
    return [_owner_out(ad, spend.get(ad.id, 0)) for ad in ads]


async def answer(
    db: AsyncSession, owner: User, business: Business, campaign_id: uuid.UUID, data: AnswerIn
) -> OwnerCampaignOut:
    campaign = await _locked(db, campaign_id, business)
    if campaign.status != S.sent or campaign.sent_at != data.sent_at:
        raise RuleError("This has changed. Refresh the page and look again")
    if data.answer == "approved" and campaign.ends_on < local_today():
        raise RuleError("The last day of this one has passed")
    if data.answer == "approved":
        await refuse_if_overdue(db, business.id, "Please pay your open invoice first")
    campaign.status, campaign.owner_note = S(data.answer), data.note
    if data.answer == "approved":
        campaign.approved_at = utc_now()
    _log(db, owner, f"campaign.{data.answer}", campaign, note=data.note, **_content(campaign))
    result = _owner_out(campaign, 0)  # it has not run yet
    await db.commit()
    return result

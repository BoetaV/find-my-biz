"""Customer leads. The booking form makes them, or the owner adds one from a chat or call."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import ColumnElement, Select, case, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import LOCAL, local_today, utc_now
from app.models import (
    AuditLog,
    AvailabilityRule,
    Booking,
    BookingStatus,
    Business,
    Campaign,
    ClickEvent,
    Job,
    Lead,
    LeadSource,
    LeadStatus,
    LostReason,
    User,
)
from app.schemas.marketing import (
    CampaignResult,
    LeadIn,
    LeadOut,
    LeadPage,
    LeadStatusIn,
    ResultsOut,
    SourceResult,
)
from app.services import tracking
from app.services.businesses import NotFoundError, RuleError

SAME_LEAD = timedelta(days=30)
LATE_AFTER = timedelta(hours=24)
REMIND_AFTER = timedelta(hours=1)

L = LeadStatus
CLOSED = (L.completed, L.lost)
_OPEN_BOOKING = (BookingStatus.requested, BookingStatus.confirmed)


def reminder_at(hours: list[AvailabilityRule], since: datetime) -> datetime | None:
    """One hour of opening time after `since`, so nobody is reminded at night."""
    left = REMIND_AFTER
    today = since.astimezone(LOCAL).date()
    rules = {rule.weekday: rule for rule in hours}
    for offset in range(15):
        day = today + timedelta(days=offset)
        if rule := rules.get(day.weekday()):
            opens = max(datetime.combine(day, rule.opens, LOCAL).astimezone(UTC), since)
            closes = datetime.combine(day, rule.closes, LOCAL).astimezone(UTC)
            if closes - opens >= left:
                return opens + left
            left -= max(closes - opens, timedelta(0))
    return None


def _log(
    db: AsyncSession, lead: Lead, actor: User | None, old: str | None, action: str = "lead.status"
) -> None:
    db.add(
        AuditLog(
            actor_id=actor.id if actor else None,
            action=action,
            entity_type="lead",
            entity_id=str(lead.id),
            detail={"old": old, "new": lead.status},
        )
    )


async def _upsert(
    db: AsyncSession,
    business: Business,
    *,
    name: str,
    phone: str,
    wants: str,
    source: LeadSource,
    campaign: Campaign | None,
) -> tuple[Lead, str | None]:
    """The lead for this contact, and its old status. Needs the business to be locked.

    Someone who comes back within 30 days is the same lead, unless that job is done.
    """
    lead = await db.scalar(
        select(Lead)
        .where(
            Lead.business_id == business.id,
            Lead.customer_phone == phone,
            Lead.last_contact_at >= utc_now() - SAME_LEAD,
            Lead.status != L.completed,
        )
        .order_by(Lead.last_contact_at.desc())
        .limit(1)
        .with_for_update()
    )
    old = lead.status if lead else None
    if lead is None:
        lead = Lead(id=uuid.uuid4(), business_id=business.id, customer_phone=phone, source=source)
        db.add(lead)
    lead.customer_name = name
    lead.wants = wants or lead.wants or ""
    lead.last_contact_at = utc_now()
    if campaign:
        lead.campaign_id, lead.source = campaign.id, campaign.channel
    return lead, old


async def from_booking(
    db: AsyncSession, business: Business, booking: Booking, campaign: Campaign | None
) -> Lead:
    with db.no_autoflush:
        lead, old = await _upsert(
            db,
            business,
            name=booking.customer_name,
            phone=booking.customer_phone,
            wants=booking.service_name,
            source=LeadSource.booking_form,
            campaign=campaign,
        )
        lead.status, lead.lost_reason = L.new, None
        if old != L.new:  # someone already waiting keeps their place in the queue
            lead.waiting_since, lead.answered_at = utc_now(), None
    await db.flush()
    if old != L.new:
        _log(db, lead, None, old)
        if remind := reminder_at(business.hours, utc_now()):
            db.add(Job(kind="owner_lead_waiting", lead_id=lead.id, run_at=remind))
    return lead


def _answered(lead: Lead) -> None:
    if lead.waiting_since and lead.answered_at is None:
        lead.answered_at = utc_now()


async def follow_booking(db: AsyncSession, booking: Booking, actor: User | None) -> None:
    """Keep the lead in step after its booking changed."""
    if booking.lead_id is None:
        return
    lead = await db.scalar(select(Lead).where(Lead.id == booking.lead_id).with_for_update())
    if lead is None:
        return
    declined = LostReason.not_available if actor else LostReason.cancelled
    outcomes: dict[BookingStatus, tuple[LeadStatus, LostReason | None]] = {
        BookingStatus.confirmed: (L.booked, None),
        BookingStatus.completed: (L.completed, None),
        BookingStatus.declined: (L.lost, LostReason.not_available),
        BookingStatus.cancelled: (L.lost, declined),
        BookingStatus.no_show: (L.lost, LostReason.cancelled),
    }
    status, reason = outcomes[BookingStatus(booking.status)]
    if actor:
        _answered(lead)
    others = set(
        await db.scalars(
            select(Booking.status).where(
                Booking.lead_id == lead.id,
                Booking.id != booking.id,
                Booking.status.in_(_OPEN_BOOKING),
            )
        )
    )
    if status in CLOSED and others:
        # This customer has another booking, so the lead is still open.
        status = L.booked if BookingStatus.confirmed in others else L.new
        reason = None
    if lead.status != status:
        old, lead.status = lead.status, status
        _log(db, lead, actor, old)
    lead.lost_reason = reason


# --- Owner ---

View = Literal["open", "closed"]


def _has_open_booking() -> ColumnElement[bool]:
    return exists().where(Booking.lead_id == Lead.id, Booking.status.in_(_OPEN_BOOKING))


def _is_late() -> ColumnElement[bool]:
    return (Lead.status == L.new) & func.coalesce(
        Lead.waiting_since < utc_now() - LATE_AFTER, False
    )


def _rows(business: Business) -> Select[Lead, bool, bool]:
    return select(Lead, _has_open_booking(), _is_late()).where(Lead.business_id == business.id)


def _out(lead: Lead, has_open_booking: bool, is_late: bool) -> LeadOut:
    fields = set(LeadOut.model_fields) - {"has_open_booking", "is_late"}
    return LeadOut.model_validate(
        {
            **{field: getattr(lead, field) for field in fields},
            "has_open_booking": has_open_booking,
            "is_late": is_late,
        }
    )


async def _one(db: AsyncSession, business: Business, lead_id: uuid.UUID) -> LeadOut:
    row = (await db.execute(_rows(business).where(Lead.id == lead_id))).one()
    return _out(*row)


async def list_for_owner(
    db: AsyncSession, business: Business, view: View, limit: int, offset: int
) -> LeadPage:
    where = Lead.status.in_(CLOSED) if view == "closed" else Lead.status.not_in(CLOSED)
    total = await db.scalar(
        select(func.count()).select_from(Lead).where(Lead.business_id == business.id, where)
    )
    # People who are waiting come first, longest wait at the top.
    waiting = case((Lead.status == L.new, Lead.waiting_since))
    rows = await db.execute(
        _rows(business)
        .where(where)
        .order_by(waiting.asc().nulls_last(), Lead.last_contact_at.desc(), Lead.id)
        .limit(limit)
        .offset(offset)
    )
    return LeadPage(total=total or 0, items=[_out(*row) for row in rows])


async def add_by_owner(db: AsyncSession, owner: User, business: Business, data: LeadIn) -> LeadOut:
    # Two quick taps on "Add" must not make two leads.
    await db.execute(
        select(Business.id).where(Business.id == business.id).with_for_update(key_share=True)
    )
    campaign = await tracking.find_campaign(db, business, data.code)
    if data.code and campaign is None:
        raise RuleError("We do not know that reference. Check it, or leave it empty")
    with db.no_autoflush:
        lead, old = await _upsert(
            db,
            business,
            name=data.name,
            phone=data.phone,
            wants=data.wants,
            source=data.source,
            campaign=campaign,
        )
        if old is None or old == L.lost:
            # The owner is already talking to this person, so nobody is waiting.
            lead.status, lead.lost_reason = L.contacted, None
    await db.flush()
    if old != lead.status:
        _log(db, lead, owner, old)
    await db.commit()
    return await _one(db, business, lead.id)


async def _own(db: AsyncSession, business: Business, lead_id: uuid.UUID) -> Lead:
    lead: Lead | None = await db.scalar(
        select(Lead).where(Lead.id == lead_id, Lead.business_id == business.id).with_for_update()
    )
    if lead is None:
        raise NotFoundError
    return lead


async def _refuse_open_booking(db: AsyncSession, lead: Lead) -> None:
    open_booking = await db.scalar(
        select(Booking.id)
        .where(Booking.lead_id == lead.id, Booking.status.in_(_OPEN_BOOKING))
        .limit(1)
    )
    if open_booking:
        raise RuleError("This customer has an open booking. Answer or finish that booking first")


async def change_by_owner(
    db: AsyncSession, owner: User, business: Business, lead_id: uuid.UUID, data: LeadStatusIn
) -> LeadOut:
    lead = await _own(db, business, lead_id)
    if data.status is L.new:
        raise RuleError("A lead you have seen cannot be new again")
    await _refuse_open_booking(db, lead)
    _answered(lead)
    old, lead.status = lead.status, data.status
    lead.lost_reason = data.lost_reason
    _log(db, lead, owner, old)
    await db.commit()
    return await _one(db, business, lead_id)


async def remove(db: AsyncSession, owner: User, business: Business, lead_id: uuid.UUID) -> None:
    """For mistakes, and when a customer asks to be forgotten."""
    lead = await _own(db, business, lead_id)
    await _refuse_open_booking(db, lead)
    _log(db, lead, owner, lead.status, "lead.removed")
    await db.delete(lead)
    await db.commit()


_CAMPAIGN_FIELDS = ("id", "name", "kind", "channel", "starts_on", "ends_on")


async def results(db: AsyncSession, business: Business, month: date | None) -> ResultsOut:
    """What this month's visitors, leads and requests came to. Each is counted by its own date."""
    first = (month or local_today()).replace(day=1)
    after = (first + timedelta(days=32)).replace(day=1)
    start = datetime.combine(first, datetime.min.time(), LOCAL)
    end = datetime.combine(after, datetime.min.time(), LOCAL)

    async def count(model: Any, group: Any, at: Any, *where: Any) -> dict[str, int]:
        rows = await db.execute(
            select(group, func.count())
            .where(model.business_id == business.id, at >= start, at < end, *where)
            .group_by(group)
        )
        return {key: number for key, number in rows}

    clicks = await count(ClickEvent, ClickEvent.type, ClickEvent.at)
    leads = await count(Lead, Lead.source, Lead.created_at)
    confirmed = Booking.status.in_(tracking.CONFIRMED)
    bookings = await count(Booking, Booking.source, Booking.created_at, confirmed)
    campaigns = (
        await db.scalars(
            select(Campaign)
            .where(
                Campaign.business_id == business.id,
                Campaign.approved_at.is_not(None),
                Campaign.starts_on < after,
                or_(Campaign.ends_on >= first, Campaign.created_at >= start),
            )
            .order_by(Campaign.starts_on.desc(), Campaign.created_at.desc())
            .limit(100)
        )
    ).all()
    per_campaign = await tracking.count_by_campaign(db, [c.id for c in campaigns], (start, end))
    replies, median = (
        await db.execute(
            select(
                func.count(),
                func.percentile_cont(0.5).within_group(
                    func.extract("epoch", Lead.answered_at - Lead.waiting_since)
                ),
            ).where(
                Lead.business_id == business.id,
                Lead.answered_at >= utc_now() - timedelta(days=30),
            )
        )
    ).one()
    late = await db.scalar(
        select(func.count()).select_from(Lead).where(Lead.business_id == business.id, _is_late())
    )
    return ResultsOut(
        month=first,
        views=clicks.get("view", 0),
        whatsapp_taps=clicks.get("whatsapp", 0),
        booking_opens=clicks.get("book", 0),
        leads=sum(leads.values()),
        bookings=sum(bookings.values()),
        sources=[
            SourceResult(source=s, leads=leads.get(s, 0), bookings=bookings.get(s, 0))
            for s in LeadSource
            if leads.get(s) or bookings.get(s)
        ],
        campaigns=[
            CampaignResult.model_validate(
                {
                    **{f: getattr(c, f) for f in _CAMPAIGN_FIELDS},
                    **per_campaign[c.id],
                }
            )
            for c in campaigns
        ],
        late_leads=late or 0,
        reply_minutes=None if median is None else max(1, round(float(median) / 60)),
        replies=replies,
    )

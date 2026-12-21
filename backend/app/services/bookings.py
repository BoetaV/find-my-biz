"""Bookings. Status changes happen only here, and each one is logged."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.clock import LOCAL, local_today, utc_now
from app.models import (
    AuditLog,
    Booking,
    BookingStatus,
    Business,
    BusinessStatus,
    Job,
    Service,
    TimeOff,
    User,
)
from app.schemas.booking import (
    BookingIn,
    BookingPage,
    BookingSummary,
    CustomerBookingOut,
    DaySlots,
    OwnerBookingOut,
    TimeOffIn,
    TimeOffOut,
)
from app.services.businesses import NotFoundError, RuleError

SLOT_STEP = timedelta(minutes=30)
MIN_NOTICE = timedelta(hours=2)
MAX_DAYS_AHEAD = 60
MAX_OPEN_PER_PHONE = 3
MAX_TIME_OFF = 50
REMINDER_BEFORE = timedelta(hours=24)

S = BookingStatus
BLOCKING = (S.requested, S.confirmed)
TRANSITIONS: dict[BookingStatus, tuple[BookingStatus, ...]] = {
    S.requested: (S.confirmed, S.declined, S.cancelled),
    S.confirmed: (S.completed, S.no_show, S.cancelled),
}

_starts = func.lower(Booking.during)
_ends = func.upper(Booking.during)


# --- Free times ---


async def _bookable(db: AsyncSession, slug: str, service_id: uuid.UUID) -> tuple[Business, Service]:
    business = await db.scalar(
        select(Business).where(Business.slug == slug, Business.status == BusinessStatus.active)
    )
    if business:
        for service in business.services:
            if service.id == service_id:
                return business, service
    raise NotFoundError


async def _free_starts(
    db: AsyncSession, business: Business, service: Service, first: date, last: date
) -> list[DaySlots]:
    opening = datetime.combine(first, datetime.min.time(), LOCAL)
    closing = datetime.combine(last + timedelta(days=1), datetime.min.time(), LOCAL)
    booked = await db.scalars(
        select(Booking.during).where(
            Booking.business_id == business.id,
            Booking.status.in_(BLOCKING),
            Booking.during.overlaps(Range(opening, closing)),
        )
    )
    away = await db.scalars(
        select(TimeOff).where(
            TimeOff.business_id == business.id,
            TimeOff.starts_at < closing,
            TimeOff.ends_at > opening,
        )
    )
    busy = [(b.lower, b.upper) for b in booked if b.lower and b.upper]
    busy += [(t.starts_at, t.ends_at) for t in away]
    hours = {rule.weekday: rule for rule in business.hours}
    length = timedelta(minutes=service.duration_minutes)
    earliest = utc_now() + MIN_NOTICE

    days = []
    for offset in range((last - first).days + 1):
        day = first + timedelta(days=offset)
        starts = []
        if rule := hours.get(day.weekday()):
            start = datetime.combine(day, rule.opens, LOCAL).astimezone(UTC)
            closes = datetime.combine(day, rule.closes, LOCAL).astimezone(UTC)
            while start + length <= closes:
                end = start + length
                if start >= earliest and all(end <= b or start >= e for b, e in busy):
                    starts.append(start)
                start += SLOT_STEP
        days.append(DaySlots(day=day, starts=starts))
    return days


async def free_days(
    db: AsyncSession, slug: str, service_id: uuid.UUID, first: date | None, count: int
) -> list[DaySlots]:
    business, service = await _bookable(db, slug, service_id)
    today = local_today()
    limit = today + timedelta(days=MAX_DAYS_AHEAD)
    first = max(first or today, today)
    if first > limit:
        return []
    last = min(first + timedelta(days=count - 1), limit)
    return await _free_starts(db, business, service, first, last)


# --- Creating and changing ---


def _queue(db: AsyncSession, booking: Booking, kind: str, run_at: datetime | None = None) -> None:
    db.add(Job(kind=kind, booking_id=booking.id, run_at=run_at or utc_now()))


def _log(db: AsyncSession, booking: Booking, actor: User | None, old: str | None) -> None:
    db.add(
        AuditLog(
            actor_id=actor.id if actor else None,
            action="booking.status",
            entity_type="booking",
            entity_id=str(booking.id),
            detail={"old": old, "new": booking.status, "by": "owner" if actor else "customer"},
        )
    )


async def request_booking(db: AsyncSession, slug: str, data: BookingIn) -> Booking:
    business, service = await _bookable(db, slug, data.service_id)
    start = data.starts_at.astimezone(UTC)
    day = start.astimezone(LOCAL).date()
    taken = RuleError("That time is no longer free. Please choose another time")
    if not local_today() <= day <= local_today() + timedelta(days=MAX_DAYS_AHEAD):
        raise taken
    [free] = await _free_starts(db, business, service, day, day)
    if start not in free.starts:
        raise taken
    waiting = await _count(
        db,
        Booking.business_id == business.id,
        Booking.customer_phone == data.phone,
        Booking.status == S.requested,
        _starts > utc_now(),
    )
    if waiting >= MAX_OPEN_PER_PHONE:
        raise RuleError("You already have requests waiting for this business to answer")

    booking = Booking(
        id=uuid.uuid4(),
        business_id=business.id,
        service_id=service.id,
        service_name=service.name,
        price_type=service.price_type,
        price_cents=service.price_cents,
        callout_fee_cents=service.callout_fee_cents,
        customer_name=data.name,
        customer_phone=data.phone,
        customer_email=data.email,
        suburb=data.suburb,
        details=data.details,
        during=Range(start, start + timedelta(minutes=service.duration_minutes), bounds="[)"),
        status=S.requested,
        source="booking_form",
    )
    db.add(booking)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        # Someone else booked an overlapping time after we looked.
        if "ex_bookings_no_overlap" in str(exc.orig):
            raise taken from exc
        raise
    _log(db, booking, None, None)
    _queue(db, booking, "owner_new_request")
    _queue(db, booking, "customer_requested")
    await db.commit()
    return booking


def _allowed(booking: Booking, *, owner: bool) -> list[BookingStatus]:
    status, started = S(booking.status), booking.starts_at <= utc_now()
    result = []
    for new in TRANSITIONS.get(status, ()):
        if owner:
            ok = {
                S.confirmed: not started,
                S.completed: started,
                S.no_show: started,
                # An owner declines a request. Only the customer cancels one.
                S.cancelled: status is S.confirmed,
            }.get(new, True)
        else:
            ok = new is S.cancelled and not started
        if ok:
            result.append(new)
    return result


async def _change(
    db: AsyncSession, booking: Booking, new: BookingStatus, *, actor: User | None, note: str
) -> None:
    if new not in _allowed(booking, owner=actor is not None):
        raise RuleError("This booking has changed. Refresh the page and try again")
    old, booking.status = booking.status, new
    booking.status_note = note or None
    _log(db, booking, actor, old)
    if actor is None:
        _queue(db, booking, "owner_cancelled")
    elif new in (S.confirmed, S.declined, S.cancelled):
        _queue(db, booking, f"customer_{new}")
    remind_at = booking.starts_at - REMINDER_BEFORE
    if new is S.confirmed and booking.customer_email and remind_at > utc_now():
        _queue(db, booking, "customer_reminder", remind_at)
    await db.commit()


# --- Customer ---


async def _by_token(db: AsyncSession, token: str, *, lock: bool = False) -> Booking:
    query = (
        select(Booking).options(joinedload(Booking.business)).where(Booking.manage_token == token)
    )
    if lock:
        query = query.with_for_update(of=Booking)
    booking = await db.scalar(query)
    if booking is None:
        raise NotFoundError
    return booking


def _customer_out(booking: Booking) -> CustomerBookingOut:
    shared = set(OwnerBookingOut.model_fields) & set(CustomerBookingOut.model_fields)
    return CustomerBookingOut.model_validate(
        {
            **{field: getattr(booking, field) for field in shared},
            "business_name": booking.business.name,
            "business_slug": booking.business.slug,
            "business_phone": booking.business.whatsapp_phone,
            "can_cancel": S.cancelled in _allowed(booking, owner=False),
        }
    )


async def for_customer(db: AsyncSession, token: str) -> CustomerBookingOut:
    return _customer_out(await _by_token(db, token))


async def cancel_by_customer(db: AsyncSession, token: str) -> CustomerBookingOut:
    booking = await _by_token(db, token, lock=True)
    await _change(db, booking, S.cancelled, actor=None, note="")
    return _customer_out(booking)


# --- Owner ---

View = Literal["requests", "upcoming", "unfinished", "history"]


def _in_view(view: View) -> ColumnElement[bool]:
    now = utc_now()
    if view == "requests":
        return Booking.status == S.requested
    if view == "upcoming":
        return (Booking.status == S.confirmed) & (_ends > now)
    if view == "unfinished":
        return (Booking.status == S.confirmed) & (_ends <= now)
    return Booking.status.not_in(BLOCKING)


def _owner_out(booking: Booking) -> OwnerBookingOut:
    fields = set(OwnerBookingOut.model_fields) - {"actions"}
    return OwnerBookingOut.model_validate(
        {
            **{field: getattr(booking, field) for field in fields},
            "actions": _allowed(booking, owner=True),
        }
    )


async def _count(db: AsyncSession, *where: ColumnElement[bool]) -> int:
    return await db.scalar(select(func.count()).select_from(Booking).where(*where)) or 0


async def list_for_owner(
    db: AsyncSession, business: Business, view: View, limit: int, offset: int
) -> BookingPage:
    where = (Booking.business_id == business.id, _in_view(view))
    order = _starts.desc() if view == "history" else _starts.asc()
    rows = await db.scalars(
        select(Booking).where(*where).order_by(order, Booking.id).limit(limit).offset(offset)
    )
    return BookingPage(total=await _count(db, *where), items=[_owner_out(b) for b in rows])


async def summary(db: AsyncSession, business: Business) -> BookingSummary:
    mine = Booking.business_id == business.id
    midnight = datetime.combine(local_today(), datetime.min.time(), LOCAL)
    month = midnight.replace(day=1)
    next_month = (month + timedelta(days=32)).replace(day=1)
    today = await db.scalars(
        select(Booking)
        .where(
            mine,
            Booking.status == S.confirmed,
            _starts >= midnight,
            _starts < midnight + timedelta(days=1),
        )
        .order_by(_starts)
    )
    return BookingSummary(
        requests=await _count(db, mine, _in_view("requests")),
        unfinished=await _count(db, mine, _in_view("unfinished")),
        # Jobs this month that the owner accepted and nobody cancelled.
        confirmed_this_month=await _count(
            db,
            mine,
            Booking.status.in_((S.confirmed, S.completed, S.no_show)),
            _starts >= month,
            _starts < next_month,
        ),
        today=[_owner_out(b) for b in today],
    )


async def change_by_owner(
    db: AsyncSession,
    owner: User,
    business: Business,
    booking_id: uuid.UUID,
    status: BookingStatus,
    note: str,
) -> OwnerBookingOut:
    booking = await db.scalar(
        select(Booking)
        .where(Booking.id == booking_id, Booking.business_id == business.id)
        .with_for_update()
    )
    if booking is None:
        raise NotFoundError
    await _change(db, booking, status, actor=owner, note=note)
    return _owner_out(booking)


# --- Time off ---


async def _time_off_out(db: AsyncSession, row: TimeOff) -> TimeOffOut:
    clashes = await _count(
        db,
        Booking.business_id == row.business_id,
        Booking.status.in_(BLOCKING),
        Booking.during.overlaps(Range(row.starts_at, row.ends_at)),
    )
    return TimeOffOut(id=row.id, starts_at=row.starts_at, ends_at=row.ends_at, clashes=clashes)


async def list_time_off(db: AsyncSession, business: Business) -> list[TimeOffOut]:
    rows = await db.scalars(
        select(TimeOff)
        .where(TimeOff.business_id == business.id, TimeOff.ends_at > utc_now())
        .order_by(TimeOff.starts_at)
        .limit(MAX_TIME_OFF)
    )
    return [await _time_off_out(db, row) for row in rows.all()]


async def add_time_off(db: AsyncSession, business: Business, data: TimeOffIn) -> TimeOffOut:
    if data.ends_at <= utc_now():
        raise RuleError("Choose a time that has not passed")
    if len(await list_time_off(db, business)) >= MAX_TIME_OFF:
        raise RuleError("Remove some time off first")
    row = TimeOff(business_id=business.id, starts_at=data.starts_at, ends_at=data.ends_at)
    db.add(row)
    await db.commit()
    return await _time_off_out(db, row)


async def remove_time_off(db: AsyncSession, business: Business, row_id: uuid.UUID) -> None:
    row = await db.scalar(
        select(TimeOff).where(TimeOff.id == row_id, TimeOff.business_id == business.id)
    )
    if row is None:
        raise NotFoundError
    await db.delete(row)
    await db.commit()

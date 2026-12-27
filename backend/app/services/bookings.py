"""Bookings. Status changes happen only here, and each one is logged."""

import uuid
from collections.abc import Iterable, Mapping
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from sqlalchemy import ColumnElement, func, select, text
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
    OwnReviewOut,
    TimeOffIn,
    TimeOffOut,
)
from app.services import leads, reviews, tracking, whatsapp
from app.services.businesses import NotFoundError, RuleError

SLOT_STEP = timedelta(minutes=30)
MIN_NOTICE = timedelta(hours=2)
MAX_DAYS_AHEAD = 60
MAX_OPEN_PER_PHONE = 3
MAX_TIME_OFF = 50
REMINDER_BEFORE = timedelta(hours=24)
ASK_REVIEW_AFTER = timedelta(hours=2)
# A job that is not in the list: the business sees the description and gives a quote.
OTHER_JOB = "Something else"
OTHER_JOB_MINUTES = 60

S = BookingStatus
BLOCKING = (S.requested, S.confirmed)
TRANSITIONS: dict[BookingStatus, tuple[BookingStatus, ...]] = {
    S.requested: (S.confirmed, S.declined, S.cancelled),
    S.confirmed: (S.completed, S.no_show, S.cancelled),
}

type Span = tuple[datetime, datetime]

_starts = func.lower(Booking.during)
_ends = func.upper(Booking.during)


# --- Free times ---


def _has_room(start: datetime, end: datetime, booked: list[Span], limit: int) -> bool:
    """Whether fewer than `limit` bookings run at every moment between start and end."""
    clashes = [(b, e) for b, e in booked if b < end and e > start]
    moments = [start, *(b for b, _ in clashes if b > start)]
    return all(sum(b <= m < e for b, e in clashes) < limit for m in moments)


async def _bookable(
    db: AsyncSession, slug: str, service_id: uuid.UUID | None, *, lock: bool = False
) -> tuple[Business, Service]:
    query = select(Business).where(Business.slug == slug, Business.status == BusinessStatus.active)
    if lock:
        # Requests for one business go one at a time, so counting and choosing a lane is safe.
        query = query.with_for_update(key_share=True)
    business = await db.scalar(query)
    if business and service_id is None and business.other_jobs and business.services:
        # Not a row of its own, so it is never saved.
        return business, Service(
            name=OTHER_JOB,
            price_type="quote",
            per_hour=False,
            duration_minutes=OTHER_JOB_MINUTES,
        )
    if business and service_id:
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
    taken = [(b.lower, b.upper) for b in booked if b.lower and b.upper]
    # Time off closes the whole business, however many customers it can help at once.
    closed = [(t.starts_at, t.ends_at) for t in away]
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
                if (
                    start >= earliest
                    and all(end <= b or start >= e for b, e in closed)
                    and _has_room(start, end, taken, business.bookings_at_once)
                ):
                    starts.append(start)
                start += SLOT_STEP
        days.append(DaySlots(day=day, starts=starts))
    return days


async def free_days(
    db: AsyncSession, slug: str, service_id: uuid.UUID | None, first: date | None, count: int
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


async def _overlapping(
    db: AsyncSession, business: Business, span: Range[datetime]
) -> list[Booking]:
    rows = await db.scalars(
        select(Booking)
        .where(
            Booking.business_id == business.id,
            Booking.status.in_(BLOCKING),
            Booking.during.overlaps(span),
        )
        .order_by(_starts, Booking.id)
    )
    return list(rows)


async def _choose_lane(db: AsyncSession, business: Business, booking: Booking) -> None:
    """Give a booking a free lane. Needs the business to be locked and to have room."""
    span = booking.during
    used = {b.lane for b in await _overlapping(db, business, span)}
    free = [n for n in range(1, business.bookings_at_once + 1) if n not in used]
    if free:
        booking.lane = free[0]
        return
    # There is room at every moment, but not in one single lane. Deal the bookings that touch
    # each other out again, earliest first, which never needs more lanes than run at once.
    while True:
        group = await _overlapping(db, business, span)
        wider = Range(
            min([booking.starts_at, *(b.starts_at for b in group)]),
            max([booking.ends_at, *(b.ends_at for b in group)]),
        )
        if wider == span:
            break
        span = wider
    await db.execute(text("SET CONSTRAINTS ex_bookings_no_overlap DEFERRED"))
    lanes: list[datetime] = []  # when each lane is free again
    for item in sorted([*group, booking], key=lambda b: b.starts_at):
        lane = next((i for i, end in enumerate(lanes) if end <= item.starts_at), len(lanes))
        lanes[lane : lane + 1] = [item.ends_at]
        item.lane = lane + 1


async def request_booking(
    db: AsyncSession, slug: str, data: BookingIn, cookies: Mapping[str, str]
) -> Booking:
    business, service = await _bookable(db, slug, data.service_id, lock=True)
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

    # The last ad for this business that brought the visitor here in the past week, if any.
    campaign = await tracking.find_campaign(
        db, business, cookies.get(tracking.cookie_name(business))
    )
    booking = Booking(
        id=uuid.uuid4(),
        business_id=business.id,
        service_id=data.service_id,
        service_name=service.name,
        price_type=service.price_type,
        price_cents=service.price_cents,
        per_hour=service.per_hour,
        callout_fee_cents=service.callout_fee_cents,
        customer_name=data.name,
        customer_phone=data.phone,
        customer_email=data.email,
        suburb=data.suburb,
        details=data.details,
        during=Range(start, start + timedelta(minutes=service.duration_minutes), bounds="[)"),
        status=S.requested,
        source=campaign.channel if campaign else "booking_form",
        campaign_id=campaign.id if campaign else None,
    )
    await _choose_lane(db, business, booking)
    db.add(booking)
    try:
        await db.flush()
        await db.execute(text("SET CONSTRAINTS ex_bookings_no_overlap IMMEDIATE"))
    except IntegrityError as exc:
        await db.rollback()
        # Someone else booked an overlapping time after we looked.
        if "ex_bookings_no_overlap" in str(exc.orig):
            raise taken from exc
        raise
    booking.lead_id = (await leads.from_booking(db, business, booking, campaign)).id
    if data.whatsapp_consent and whatsapp.offered(business):
        whatsapp.agree(db, booking, data.whatsapp_consent)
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
    await leads.follow_booking(db, booking, actor)
    _log(db, booking, actor, old)
    if actor is None:
        _queue(db, booking, "owner_cancelled")
    elif new in (S.confirmed, S.declined, S.cancelled):
        _queue(db, booking, f"customer_{new}")
        if on_whatsapp := await whatsapp.wanted(db, booking.id):
            _queue(db, booking, f"whatsapp_{new}")
        remind_at = booking.starts_at - REMINDER_BEFORE
        if new is S.confirmed and remind_at > utc_now():
            if booking.customer_email:
                _queue(db, booking, "customer_reminder", remind_at)
            if on_whatsapp:
                _queue(db, booking, "whatsapp_reminder", remind_at)
    if new is S.completed and booking.customer_email and await reviews.can_write(db, booking):
        _queue(db, booking, "customer_review", utc_now() + ASK_REVIEW_AFTER)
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


async def _customer_out(db: AsyncSession, booking: Booking) -> CustomerBookingOut:
    review = await reviews.of_booking(db, booking)
    shared = set(OwnerBookingOut.model_fields) & set(CustomerBookingOut.model_fields)
    return CustomerBookingOut.model_validate(
        {
            **{field: getattr(booking, field) for field in shared},
            "business_name": booking.business.name,
            "business_slug": booking.business.slug,
            "business_phone": booking.business.whatsapp_phone,
            "can_cancel": S.cancelled in _allowed(booking, owner=False),
            "can_review": await reviews.can_write(db, booking),
            "whatsapp_updates": await whatsapp.wanted(db, booking.id),
            "review_name": reviews.first_name(booking),
            "review": OwnReviewOut.model_validate(review) if review else None,
        }
    )


async def for_customer(db: AsyncSession, token: str) -> CustomerBookingOut:
    return await _customer_out(db, await _by_token(db, token))


async def cancel_by_customer(db: AsyncSession, token: str) -> CustomerBookingOut:
    booking = await _by_token(db, token, lock=True)
    await _change(db, booking, S.cancelled, actor=None, note="")
    return await _customer_out(db, booking)


async def stop_whatsapp(db: AsyncSession, token: str) -> CustomerBookingOut:
    booking = await _by_token(db, token)
    await whatsapp.stop(db, booking)
    return await _customer_out(db, booking)


async def review_by_customer(
    db: AsyncSession, token: str, rating: int, words: str
) -> CustomerBookingOut:
    booking = await _by_token(db, token, lock=True)
    await reviews.save(db, booking, rating, words)
    return await _customer_out(db, booking)


async def remove_review_by_customer(db: AsyncSession, token: str) -> CustomerBookingOut:
    booking = await _by_token(db, token, lock=True)
    await reviews.remove(db, booking)
    return await _customer_out(db, booking)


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


async def _owner_out(db: AsyncSession, bookings: Iterable[Booking]) -> list[OwnerBookingOut]:
    rows = list(bookings)
    fields = set(OwnerBookingOut.model_fields) - {"actions", "whatsapp"}
    on_whatsapp = await whatsapp.states(db, [b.id for b in rows])
    return [
        OwnerBookingOut.model_validate(
            {
                **{field: getattr(booking, field) for field in fields},
                "whatsapp": on_whatsapp.get(booking.id),
                "actions": _allowed(booking, owner=True),
            }
        )
        for booking in rows
    ]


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
    return BookingPage(total=await _count(db, *where), items=await _owner_out(db, rows))


async def summary(db: AsyncSession, business: Business) -> BookingSummary:
    mine = Booking.business_id == business.id
    midnight = datetime.combine(local_today(), datetime.min.time(), LOCAL)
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
        today=await _owner_out(db, today),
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
    [out] = await _owner_out(db, [booking])
    return out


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

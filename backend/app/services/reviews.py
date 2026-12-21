"""Reviews. Only a customer with a completed booking writes one, and only an admin hides one."""

import uuid
from collections.abc import Collection
from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager, joinedload

from app.core.clock import utc_now
from app.models import (
    AuditLog,
    Booking,
    BookingStatus,
    Business,
    HiddenFor,
    Job,
    Review,
    User,
)
from app.schemas.business import PublicReviewOut, RatingOut
from app.schemas.review import (
    AdminReviewOut,
    AdminReviewPage,
    OwnerReviewOut,
    OwnerReviewPage,
)
from app.services.businesses import NotFoundError, RuleError

WINDOW = timedelta(days=90)
SHOWN = 20
# Leaves time to correct a typing mistake before the owner is told.
TELL_OWNER_AFTER = timedelta(minutes=10)

_public = Review.hidden_for.is_(None)
_reported = Review.report.is_not(None) & Review.checked_at.is_(None)


def first_name(booking: Booking) -> str:
    """The only thing the public sees about the customer."""
    return booking.customer_name.split()[0][:30]


def _log(db: AsyncSession, review: Review, action: str, actor: User | None, **detail: str) -> None:
    # Never the text itself: it may have to be forgotten.
    db.add(
        AuditLog(
            actor_id=actor.id if actor else None,
            action=f"review.{action}",
            entity_type="review",
            entity_id=str(review.id),
            detail={"rating": review.rating, **detail},
        )
    )


# --- Public ---


async def ratings(
    db: AsyncSession, business_ids: Collection[uuid.UUID]
) -> dict[uuid.UUID, RatingOut]:
    rows = await db.execute(
        select(Review.business_id, func.avg(Review.rating), func.count())
        .where(Review.business_id.in_(business_ids), _public)
        .group_by(Review.business_id)
    )
    return {key: RatingOut(average=round(float(avg), 1), count=n) for key, avg, n in rows}


async def newest(db: AsyncSession, business: Business) -> list[PublicReviewOut]:
    rows = await db.scalars(
        select(Review)
        .options(joinedload(Review.booking))
        .where(Review.business_id == business.id, _public)
        .order_by(Review.written_at.desc(), Review.id)
        .limit(SHOWN)
    )
    return [
        PublicReviewOut(
            name=first_name(r.booking),
            rating=r.rating,
            text=r.text,
            written_at=r.written_at,
            reply=r.reply,
        )
        for r in rows
    ]


# --- Customer. The booking service checks the private link and locks the booking first. ---


async def of_booking(db: AsyncSession, booking: Booking) -> Review | None:
    review: Review | None = await db.scalar(select(Review).where(Review.booking_id == booking.id))
    return review


async def can_write(db: AsyncSession, booking: Booking) -> bool:
    if booking.status != BookingStatus.completed or booking.ends_at + WINDOW < utc_now():
        return False
    business = await db.get_one(Business, booking.business_id)
    owner = await db.get_one(User, business.owner_id)
    # Nobody reviews their own business.
    return booking.customer_phone not in (business.whatsapp_phone, owner.phone) and (
        booking.customer_email is None or booking.customer_email != owner.email
    )


async def save(db: AsyncSession, booking: Booking, rating: int, text: str) -> None:
    if not await can_write(db, booking):
        raise RuleError("This booking cannot be reviewed")
    review = await of_booking(db, booking)
    if review and review.hidden_for:
        raise RuleError("We hid this review, so it cannot be changed")
    if review and (review.rating, review.text) == (rating, text):
        return
    action = "changed" if review else "written"
    if review is None:
        review = Review(id=uuid.uuid4(), booking_id=booking.id, business_id=booking.business_id)
        db.add(review)
    review.rating, review.text, review.written_at = rating, text, utc_now()
    # These were about the old text.
    review.reply = review.report = review.checked_at = None
    _log(db, review, action, None)
    told = await db.scalar(
        select(Job.id).where(
            Job.booking_id == booking.id, Job.kind == "owner_review", Job.status == "queued"
        )
    )
    if told is None:
        db.add(Job(kind="owner_review", booking_id=booking.id, run_at=utc_now() + TELL_OWNER_AFTER))
    await db.commit()


async def remove(db: AsyncSession, booking: Booking) -> None:
    review = await of_booking(db, booking)
    if review is None:
        return
    if review.hidden_for:
        raise RuleError("We hid this review, so it cannot be changed")
    _log(db, review, "removed", None)
    await db.delete(review)
    await db.commit()


# --- Owner ---


def _owner_out(review: Review) -> OwnerReviewOut:
    fields = set(OwnerReviewOut.model_fields) - {"name", "reference"}
    return OwnerReviewOut.model_validate(
        {
            **{field: getattr(review, field) for field in fields},
            "name": first_name(review.booking),
            "reference": review.booking.reference,
        }
    )


async def list_for_owner(
    db: AsyncSession, business: Business, limit: int, offset: int
) -> OwnerReviewPage:
    mine = Review.business_id == business.id
    rows = await db.scalars(
        select(Review)
        .options(joinedload(Review.booking))
        .where(mine)
        .order_by(Review.written_at.desc(), Review.id)
        .limit(limit)
        .offset(offset)
    )
    return OwnerReviewPage(
        total=await _count(db, mine),
        rating=(await ratings(db, [business.id])).get(business.id),
        items=[_owner_out(r) for r in rows],
    )


async def _locked(db: AsyncSession, written_at: datetime, *where: ColumnElement[bool]) -> Review:
    review: Review | None = await db.scalar(
        select(Review)
        .options(joinedload(Review.booking), joinedload(Review.business))
        .where(*where)
        .with_for_update(of=Review)
    )
    if review is None:
        raise NotFoundError
    if review.written_at != written_at:
        raise RuleError("The customer changed this review. Refresh the page and read it again")
    return review


async def reply(
    db: AsyncSession,
    owner: User,
    business: Business,
    review_id: uuid.UUID,
    written_at: datetime,
    text: str,
) -> OwnerReviewOut:
    review = await _locked(
        db, written_at, Review.id == review_id, Review.business_id == business.id
    )
    if review.hidden_for:
        raise RuleError("This review is hidden, so there is nothing to answer")
    review.reply = text or None
    _log(db, review, "replied" if text else "reply_removed", owner)
    await db.commit()
    return _owner_out(review)


async def report(
    db: AsyncSession,
    owner: User,
    business: Business,
    review_id: uuid.UUID,
    written_at: datetime,
    reason: str,
) -> OwnerReviewOut:
    review = await _locked(
        db, written_at, Review.id == review_id, Review.business_id == business.id
    )
    if review.report or review.checked_at:
        raise RuleError("This review was already reported or checked")
    review.report = reason
    _log(db, review, "reported", owner)
    await db.commit()
    return _owner_out(review)


# --- Admin ---

View = Literal["reported", "hidden", "all"]


async def _count(db: AsyncSession, *where: ColumnElement[bool]) -> int:
    return await db.scalar(select(func.count()).select_from(Review).where(*where)) or 0


async def reported_count(db: AsyncSession) -> int:
    return await _count(db, _reported)


def _admin_out(review: Review) -> AdminReviewOut:
    return AdminReviewOut(
        **_owner_out(review).model_dump(),
        business_name=review.business.name,
        business_slug=review.business.slug,
        is_demo=review.business.is_demo,
    )


async def list_for_admin(db: AsyncSession, view: View, limit: int, offset: int) -> AdminReviewPage:
    where: list[ColumnElement[bool]] = []
    if view != "all":
        where = [_reported if view == "reported" else ~_public]
    rows = await db.scalars(
        select(Review)
        .join(Review.business)
        .options(contains_eager(Review.business), joinedload(Review.booking))
        .where(*where)
        .order_by(Review.written_at.desc(), Review.id)
        .limit(limit)
        .offset(offset)
    )
    return AdminReviewPage(total=await _count(db, *where), items=[_admin_out(r) for r in rows])


async def decide(
    db: AsyncSession,
    admin: User,
    review_id: uuid.UUID,
    written_at: datetime,
    hidden_for: HiddenFor | None,
) -> AdminReviewOut:
    review = await _locked(db, written_at, Review.id == review_id)
    review.hidden_for, review.checked_at = hidden_for, utc_now()
    _log(db, review, "hidden" if hidden_for else "kept", admin, reason=hidden_for or "")
    await db.commit()
    return _admin_out(review)


async def remove_reply(
    db: AsyncSession, admin: User, review_id: uuid.UUID, written_at: datetime
) -> AdminReviewOut:
    """For a reply that is abusive or gives away who the customer is."""
    review = await _locked(db, written_at, Review.id == review_id)
    review.reply = None
    _log(db, review, "reply_removed", admin)
    await db.commit()
    return _admin_out(review)

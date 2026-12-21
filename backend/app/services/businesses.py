"""Owner profiles and the approval flow. Status changes happen only here, and are logged."""

import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.clock import local_today
from app.core.text import slugify
from app.models import (
    AuditLog,
    AvailabilityRule,
    Business,
    BusinessStatus,
    Place,
    Service,
    Trade,
    User,
    Verification,
    VerificationStatus,
)
from app.schemas.business import AdminBusinessOut, OwnBusinessOut, ProfileIn


class RuleError(Exception):
    """The request is understood but not allowed. The message is safe to show."""


class NotFoundError(Exception):
    pass


Missing = Literal["whatsapp", "services", "hours"]

ADMIN_TRANSITIONS = {
    (BusinessStatus.pending, BusinessStatus.active),
    (BusinessStatus.pending, BusinessStatus.draft),
    (BusinessStatus.active, BusinessStatus.suspended),
    (BusinessStatus.suspended, BusinessStatus.active),
}


def missing_parts(business: Business) -> list[Missing]:
    checks: list[tuple[Missing, bool]] = [
        ("whatsapp", bool(business.whatsapp_phone)),
        ("services", bool(business.services)),
        ("hours", bool(business.hours)),
    ]
    return [part for part, present in checks if not present]


def _own_fields(business: Business) -> dict[str, Any]:
    fields = set(OwnBusinessOut.model_fields) - {"name_locked", "missing"}
    return {
        **{name: getattr(business, name) for name in fields},
        "name_locked": business.approved_at is not None,
        "missing": missing_parts(business),
    }


def own_out(business: Business) -> OwnBusinessOut:
    return OwnBusinessOut.model_validate(_own_fields(business))


def admin_out(business: Business) -> AdminBusinessOut:
    """Needs `business.owner` to be loaded."""
    owner = business.owner
    return AdminBusinessOut.model_validate(
        {
            **_own_fields(business),
            "owner_name": owner.name,
            "owner_email": owner.email,
            "owner_phone": owner.phone,
        }
    )


def log(db: AsyncSession, actor: User, action: str, business: Business, **detail: Any) -> None:
    db.add(
        AuditLog(
            actor_id=actor.id,
            action=action,
            entity_type="business",
            entity_id=str(business.id),
            detail=detail,
        )
    )


async def for_owner(
    db: AsyncSession, owner_id: uuid.UUID, *, lock: bool = False
) -> Business | None:
    query = select(Business).where(Business.owner_id == owner_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    business: Business | None = await db.scalar(query)
    return business


async def _free_slug(db: AsyncSession, name: str) -> str:
    base = slugify(name)[:100] or "business"
    if await db.scalar(select(Business.id).where(Business.slug == base)) is None:
        return base
    return f"{base}-{uuid.uuid4().hex[:6]}"


async def save_profile(db: AsyncSession, owner: User, data: ProfileIn) -> Business:
    business = await for_owner(db, owner.id, lock=True)
    created = business is None
    if business is None:
        business = Business(
            owner_id=owner.id,
            slug=await _free_slug(db, data.name),
            name=data.name,
            status=BusinessStatus.draft,
            is_demo=False,
            trades=[],
            areas=[],
            services=[],
            hours=[],
            photos=[],
            registrations=[],
        )
        db.add(business)
    if business.approved_at and data.name != business.name:
        raise RuleError("The name was checked when we approved you, so it cannot be changed here")

    trades = (
        await db.scalars(select(Trade).where(Trade.slug.in_(data.trades), Trade.is_active))
    ).all()
    areas = (
        await db.scalars(
            select(Place).where(Place.slug.in_(data.areas), Place.kind.in_(("town", "suburb")))
        )
    ).all()
    if len(trades) != len(data.trades) or len(areas) != len(data.areas):
        raise RuleError("Choose trades and areas from the list")

    business.name = data.name
    business.description = data.description
    business.whatsapp_phone = data.whatsapp_phone
    business.bookings_at_once = data.bookings_at_once
    business.trades = sorted(trades, key=lambda t: t.name)
    business.areas = sorted(areas, key=lambda a: a.name)
    _sync_services(business, data)
    _sync_hours(business, data)
    _sync_registrations(business, data)
    try:
        await db.flush()
    except IntegrityError as exc:  # two first saves at the same moment
        raise RuleError("Your business was just saved. Refresh the page and try again") from exc
    log(db, owner, "business.created" if created else "business.updated", business)
    await db.commit()
    return business


def _sync_services(business: Business, data: ProfileIn) -> None:
    """Keep ids stable, because bookings will refer to them."""
    existing = {service.id: service for service in business.services}
    services = []
    for position, item in enumerate(data.services):
        # An id from another business is not in `existing`, so it can never be changed here.
        service = existing.pop(item.id, None) if item.id else None
        service = service or Service(id=uuid.uuid4())
        service.name = item.name
        service.price_type = item.price_type
        service.price_cents = item.price_cents
        service.callout_fee_cents = item.callout_fee_cents
        service.duration_minutes = item.duration_minutes
        service.position = position
        services.append(service)
    business.services = services


def _sync_hours(business: Business, data: ProfileIn) -> None:
    existing = {rule.weekday: rule for rule in business.hours}
    rules = []
    for item in sorted(data.hours, key=lambda h: h.weekday):
        rule = existing.get(item.weekday) or AvailabilityRule(weekday=item.weekday)
        rule.opens, rule.closes = item.opens, item.closes
        rules.append(rule)
    business.hours = rules


def _sync_registrations(business: Business, data: ProfileIn) -> None:
    existing = {r.type: r for r in business.registrations}
    registrations = []
    for item in data.registrations:
        row = existing.get(item.type)
        if row is None or row.registration_number != item.registration_number:
            row = row or Verification(id=uuid.uuid4(), type=item.type)
            row.registration_number = item.registration_number
            # A changed number has not been checked, so any earlier result no longer counts.
            row.status = VerificationStatus.pending
            row.expires_on = row.checked_by_id = row.checked_at = None
        registrations.append(row)
    business.registrations = registrations


async def submit(db: AsyncSession, owner: User) -> Business:
    business = await for_owner(db, owner.id, lock=True)
    if business is None:
        raise NotFoundError
    if business.status != BusinessStatus.draft:
        raise RuleError("This listing has already been sent")
    if missing_parts(business):
        raise RuleError("Finish your profile before sending it")
    business.status = BusinessStatus.pending
    business.review_note = None
    log(db, owner, "business.status", business, old="draft", new="pending")
    await db.commit()
    return business


async def list_for_admin(
    db: AsyncSession, status: BusinessStatus | None, limit: int, offset: int
) -> tuple[int, Sequence[Business]]:
    query = select(Business)
    if status:
        query = query.where(Business.status == status)
    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
    # Longest wait first, so no owner is forgotten.
    rows = await db.scalars(
        query.order_by(Business.status != "pending", Business.updated_at, Business.id)
        .limit(limit)
        .offset(offset)
    )
    return total, rows.all()


async def get_for_admin(
    db: AsyncSession, business_id: uuid.UUID, *, lock: bool = False
) -> Business:
    query = select(Business).options(joinedload(Business.owner)).where(Business.id == business_id)
    if lock:
        query = query.with_for_update(of=Business)
    business: Business | None = await db.scalar(query)
    if business is None:
        raise NotFoundError
    return business


async def change_status(
    db: AsyncSession, admin: User, business_id: uuid.UUID, status: BusinessStatus, note: str
) -> Business:
    business = await get_for_admin(db, business_id, lock=True)
    old = BusinessStatus(business.status)
    if (old, status) not in ADMIN_TRANSITIONS:
        raise RuleError(f"A listing cannot go from {old} to {status}")
    if status is not BusinessStatus.active and not note:
        raise RuleError("Tell the owner why")
    if status is BusinessStatus.active:
        if missing_parts(business):
            raise RuleError("This profile is not complete")
        business.approved_at = business.approved_at or datetime.now(UTC)
    business.status = status
    business.review_note = note or None
    log(db, admin, "business.status", business, old=old, new=status, note=note)
    await db.commit()
    return business


async def check_registration(
    db: AsyncSession,
    admin: User,
    registration_id: uuid.UUID,
    *,
    verified: bool,
    expires_on: date | None,
) -> Business:
    row = await db.get(Verification, registration_id, with_for_update=True)
    if row is None:
        raise NotFoundError
    if verified and (expires_on is None or expires_on < local_today()):
        raise RuleError("Enter an expiry date that has not passed")
    row.status = VerificationStatus.verified if verified else VerificationStatus.rejected
    row.expires_on = expires_on if verified else None
    row.checked_by_id = admin.id
    row.checked_at = datetime.now(UTC)
    business = await get_for_admin(db, row.business_id)
    log(db, admin, "registration.checked", business, type=row.type, result=row.status)
    await db.commit()
    return business

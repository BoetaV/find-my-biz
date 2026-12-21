"""Automatic WhatsApp messages about a booking, only for customers who ticked the box.

They are service messages: never add promotion to them.
"""

import asyncio
import logging
import re
import uuid
from collections.abc import Collection
from datetime import datetime
from typing import Literal

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.clock import LOCAL, local_text, local_today, utc_now
from app.core.config import get_settings
from app.integrations.whatsapp import (
    BusyError,
    Incoming,
    RefusedError,
    StatusNews,
    get_sender,
    read_news,
)
from app.models import (
    Booking,
    BookingStatus,
    Business,
    Consent,
    MessageStatus,
    WhatsappMessage,
)
from app.schemas.prospect import WhatsappUse

logger = logging.getLogger(__name__)
M = MessageStatus

# Kind of message: the status the booking must still have. The texts, which Meta has to approve
# first, are in docs/whatsapp-templates.md under the name booking_{kind}.
KINDS = {
    "confirmed": BookingStatus.confirmed,
    "declined": BookingStatus.declined,
    "cancelled": BookingStatus.cancelled,
    "reminder": BookingStatus.confirmed,
}
# News can arrive in any order, so a message only moves up this list.
_ORDER = [M.sending, M.unknown, M.sent, M.failed, M.delivered, M.read]
# Stopping too easily costs nobody much, so the first word is enough.
_STOP = re.compile(r"\W*(stop|unsubscribe|opt[ -]?out|end|quit|hou op|yeka)\b", re.IGNORECASE)


def offered(business: Business) -> bool:
    """Demo businesses never send anything: their bookings are not real."""
    return get_sender() is not None and not business.is_demo


def agree(db: AsyncSession, booking: Booking, wording: str) -> None:
    db.add(
        Consent(
            booking_id=booking.id,
            channel="whatsapp",
            purpose="booking_messages",
            wording=wording,
        )
    )


_active = (Consent.channel == "whatsapp") & Consent.withdrawn_at.is_(None)


async def wanted(db: AsyncSession, booking_id: uuid.UUID) -> bool:
    found = await db.scalar(select(Consent.id).where(Consent.booking_id == booking_id, _active))
    return found is not None


async def stop(db: AsyncSession, booking: Booking) -> None:
    """The customer's button on their booking page."""
    await db.execute(
        update(Consent)
        .where(Consent.booking_id == booking.id, _active)
        .values(withdrawn_at=utc_now())
    )
    await db.commit()


async def states(
    db: AsyncSession, booking_ids: Collection[uuid.UUID]
) -> dict[uuid.UUID, Literal["on", "failed"]]:
    """For the owner: who gets our messages, and who did not get the last one."""
    on = await db.scalars(
        select(Consent.booking_id).where(Consent.booking_id.in_(booking_ids), _active)
    )
    result: dict[uuid.UUID, Literal["on", "failed"]] = dict.fromkeys(on, "on")
    last = await db.execute(
        select(WhatsappMessage.booking_id, WhatsappMessage.status)
        .ext(distinct_on(WhatsappMessage.booking_id))
        .where(WhatsappMessage.booking_id.in_(booking_ids))
        .order_by(WhatsappMessage.booking_id, WhatsappMessage.created_at.desc())
    )
    for booking_id, status in last:
        if status in (M.failed, M.unknown, M.skipped):
            result[booking_id] = "failed"
    return result


# --- Sending. Only the worker does this. ---


def _month_start() -> datetime:
    return datetime.combine(local_today().replace(day=1), datetime.min.time(), LOCAL)


async def use(db: AsyncSession) -> WhatsappUse | None:
    """How much of this month's limit is gone. None when WhatsApp is not set up."""
    if get_sender() is None:
        return None
    this_month = WhatsappMessage.created_at >= _month_start()
    count = select(func.count()).select_from(WhatsappMessage).where(this_month)
    sent = await db.scalar(count.where(WhatsappMessage.status.not_in((M.waiting, M.skipped))))
    lost = await db.scalar(
        count.where(WhatsappMessage.status.in_((M.failed, M.unknown, M.skipped)))
    )
    return WhatsappUse(
        sent=sent or 0, limit=get_settings().whatsapp_monthly_limit, not_delivered=lost or 0
    )


async def _set(
    db: AsyncSession,
    booking_id: uuid.UUID,
    kind: str,
    status: MessageStatus,
    provider_id: str | None = None,
    error_code: int | None = None,
) -> None:
    await db.execute(
        update(WhatsappMessage)
        .where(WhatsappMessage.booking_id == booking_id, WhatsappMessage.kind == kind)
        .values(status=status, provider_id=provider_id, error_code=error_code)
    )
    await db.commit()


async def send(db: AsyncSession, booking_id: uuid.UUID, kind: str, *, last_try: bool) -> None:
    """Sends a message at most once, even if we stop half-way. Raises BusyError to try later."""
    sender = get_sender()
    booking = await db.scalar(
        select(Booking)
        .options(joinedload(Booking.business))
        .where(Booking.id == booking_id)
        .execution_options(populate_existing=True)
    )
    if (
        sender is None
        or booking is None
        or booking.status != KINDS[kind]
        or (kind == "reminder" and booking.starts_at <= utc_now())
        or not offered(booking.business)
        or not await wanted(db, booking_id)
    ):
        return
    claimed = await db.scalar(
        insert(WhatsappMessage)
        .values(id=uuid.uuid4(), booking_id=booking_id, kind=kind, status=M.sending)
        .on_conflict_do_update(
            index_elements=["booking_id", "kind"],
            set_={"status": M.sending},
            where=WhatsappMessage.status == M.waiting,
        )
        .returning(WhatsappMessage.id)
    )
    if claimed is None:
        # Somebody was already sending it. If that never finished, we cannot know the result.
        await db.execute(
            update(WhatsappMessage)
            .where(
                WhatsappMessage.booking_id == booking_id,
                WhatsappMessage.kind == kind,
                WhatsappMessage.status == M.sending,
            )
            .values(status=M.unknown)
        )
        return
    used = await use(db)
    if used and used.sent > used.limit:  # this one is counted already
        logger.error("whatsapp: the monthly limit of %s is reached", used.limit)
        await _set(db, booking_id, kind, M.skipped)
        return
    words = (
        booking.customer_name.split()[0],
        booking.business.name,
        booking.service_name,
        local_text(booking.starts_at),
    )
    phone, link_end = booking.customer_phone, booking.manage_token
    await db.commit()  # from here on, nobody sends this message a second time
    try:
        provider_id = await asyncio.to_thread(
            sender.send, phone, f"booking_{kind}", words, link_end
        )
    except BusyError:
        await _set(db, booking_id, kind, M.failed if last_try else M.waiting)
        raise
    except RefusedError as exc:
        logger.error("whatsapp: booking_%s was refused, code %s", kind, exc.code)
        await _set(db, booking_id, kind, M.failed, error_code=exc.code)
    except Exception as exc:
        logger.error("whatsapp: no clear answer for booking_%s: %s", kind, type(exc).__name__)
        await _set(db, booking_id, kind, M.unknown)
    else:
        await _set(db, booking_id, kind, M.sent, provider_id)


# --- News from Meta. The router checks the signature first. ---


async def take_news(db: AsyncSession, body: bytes) -> None:
    for item in read_news(body):
        match item:
            case StatusNews(provider_id, status, error_code) if status in _ORDER:
                new = M(status)
                await db.execute(
                    update(WhatsappMessage)
                    .where(
                        WhatsappMessage.provider_id == provider_id,
                        WhatsappMessage.status.in_(_ORDER[: _ORDER.index(new)]),
                    )
                    .values(status=new, error_code=error_code)
                )
            case Incoming(phone, text) if _STOP.match(text):
                theirs = select(Booking.id).where(Booking.customer_phone == phone)
                await db.execute(
                    update(Consent)
                    .where(Consent.booking_id.in_(theirs), _active)
                    .values(withdrawn_at=utc_now())
                    .execution_options(synchronize_session=False)
                )
            case _:
                pass  # We do not keep what customers write to this number.
    await db.commit()

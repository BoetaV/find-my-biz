"""Sends emails, WhatsApp messages, invoices and card charges.

Run with: python -m app.jobs.worker
"""

import asyncio
import logging
import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.clock import utc_now
from app.core.db import get_sessionmaker
from app.integrations.email import EmailSender, get_sender
from app.models import (
    Booking,
    Business,
    Campaign,
    Invoice,
    Job,
    Lead,
    PasswordReset,
    Report,
    Review,
    User,
    UserSession,
)
from app.services import auth, billing, prospects, whatsapp
from app.services.notifications import (
    Email,
    ad_waiting,
    build,
    invoice_news,
    lead_waiting,
    password_changed,
    password_link,
    report_ready,
    review_news,
)

log = logging.getLogger("worker")

MAX_ATTEMPTS = 6
IDLE_SECONDS = 5
KEEP_FINISHED = timedelta(days=30)


async def _with_owner(db: AsyncSession, model: Any, key: uuid.UUID) -> Any:
    """A row that belongs to a business, and the email address of its owner."""
    result = await db.execute(
        select(model, User.email)
        .join(Business, Business.id == model.business_id)
        .join(User, User.id == Business.owner_id)
        .where(model.id == key)
        .execution_options(populate_existing=True)
    )
    return result.one_or_none()


async def _email_for(db: AsyncSession, job: Job) -> Email | None:
    if job.user_id:
        user = await db.get(User, job.user_id)
        if user is None or not user.is_active:
            return None
        if job.kind == "password_changed":
            return password_changed(user.email)
        return password_link(await auth.new_reset_token(db, user), user.email)
    if job.lead_id:
        row = await _with_owner(db, Lead, job.lead_id)
        return lead_waiting(*row) if row else None
    if job.campaign_id:
        row = await _with_owner(db, Campaign, job.campaign_id)
        return ad_waiting(*row) if row else None
    if job.report_id:
        row = await _with_owner(db, Report, job.report_id)
        return report_ready(*row) if row else None
    if job.invoice_id:
        row = await _with_owner(db, Invoice, job.invoice_id)
        return invoice_news(job.kind, *row) if row else None
    booking = await db.scalar(
        select(Booking)
        .options(joinedload(Booking.business).joinedload(Business.owner))
        .where(Booking.id == job.booking_id)
        .execution_options(populate_existing=True)
    )
    if booking and job.kind in ("customer_review", "owner_review"):
        review = await db.scalar(select(Review).where(Review.booking_id == booking.id))
        if job.kind == "owner_review":
            return review_news(review, booking) if review else None
        if review:
            return None  # They did not wait to be asked.
    return build(job.kind, booking) if booking else None


async def run_next(db: AsyncSession, sender: EmailSender) -> bool:
    """Do one due job. Its row stays locked meanwhile, so two workers never share a job."""
    job = await db.scalar(
        select(Job)
        .where(Job.status == "queued", Job.run_at <= utc_now())
        .order_by(Job.run_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if job is None:
        await db.rollback()
        return False
    job.attempts += 1
    try:
        if job.kind == "charge_card" and job.invoice_id:
            # This commits half-way, so it guards itself against a second charge.
            await billing.charge_card(db, job.invoice_id)
        elif job.kind.startswith("whatsapp_") and job.booking_id:
            # This commits half-way too, and never sends the same message twice.
            await whatsapp.send(
                db,
                job.booking_id,
                job.kind.removeprefix("whatsapp_"),
                last_try=job.attempts >= MAX_ATTEMPTS,
            )
        elif email := await _email_for(db, job):
            await asyncio.to_thread(sender.send, email.to, email.subject, email.body)
        job.status, job.finished_at, job.last_error = "done", utc_now(), None
    except Exception as exc:
        # The error type only: the message could contain an address or a private link.
        job.last_error = type(exc).__name__
        if job.attempts >= MAX_ATTEMPTS:
            job.status, job.finished_at = "failed", utc_now()
        else:
            job.run_at = utc_now() + timedelta(minutes=2**job.attempts)
        log.warning("job %s (%s) failed: %s", job.id, job.kind, job.last_error)
    await db.commit()
    return True


async def clean_up(db: AsyncSession) -> None:
    await db.execute(delete(Job).where(Job.finished_at < utc_now() - KEEP_FINISHED))
    await db.execute(delete(UserSession).where(UserSession.expires_at < utc_now()))
    await db.execute(delete(PasswordReset).where(PasswordReset.expires_at < utc_now()))
    await prospects.forget_quiet(db)
    await db.commit()


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    sender = get_sender()
    log.info("worker started")
    next_clean_up = next_billing = utc_now()
    while True:
        try:
            async with get_sessionmaker()() as db:
                while await run_next(db, sender):
                    pass
                if utc_now() >= next_billing:
                    await billing.run_billing(db)
                    next_billing = utc_now() + timedelta(hours=1)
                if utc_now() >= next_clean_up:
                    await clean_up(db)
                    next_clean_up = utc_now() + timedelta(hours=6)
        except Exception as exc:  # for example, the database is restarting or not migrated yet
            log.warning("worker will try again: %s", type(exc).__name__)
        await asyncio.sleep(IDLE_SECONDS)


if __name__ == "__main__":
    asyncio.run(main())

"""Sends booking emails. Run with: python -m app.jobs.worker"""

import asyncio
import logging
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.clock import utc_now
from app.core.db import get_sessionmaker
from app.integrations.email import EmailSender, get_sender
from app.models import Booking, Business, Job, UserSession
from app.services.notifications import build

log = logging.getLogger("worker")

MAX_ATTEMPTS = 6
IDLE_SECONDS = 5
KEEP_FINISHED = timedelta(days=30)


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
    booking = await db.scalar(
        select(Booking)
        .options(joinedload(Booking.business).joinedload(Business.owner))
        .where(Booking.id == job.booking_id)
        .execution_options(populate_existing=True)
    )
    job.attempts += 1
    try:
        email = build(job.kind, booking) if booking else None
        if email:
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
    await db.commit()


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    sender = get_sender()
    log.info("worker started")
    next_clean_up = utc_now()
    while True:
        try:
            async with get_sessionmaker()() as db:
                while await run_next(db, sender):
                    pass
                if utc_now() >= next_clean_up:
                    await clean_up(db)
                    next_clean_up = utc_now() + timedelta(hours=6)
        except Exception as exc:  # for example, the database is restarting or not migrated yet
            log.warning("worker will try again: %s", type(exc).__name__)
        await asyncio.sleep(IDLE_SECONDS)


if __name__ == "__main__":
    asyncio.run(main())

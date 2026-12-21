import hashlib
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import RateLimit


class RateLimitedError(Exception):
    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after


def _key(scope: str, identifier: str) -> str:
    return hashlib.sha256(f"{scope}:{identifier}".encode()).hexdigest()


async def clear(db: AsyncSession, scope: str, identifier: str) -> None:
    await db.execute(delete(RateLimit).where(RateLimit.key == _key(scope, identifier)))
    await db.commit()


async def hit(db: AsyncSession, scope: str, identifier: str, limit: int) -> None:
    """Count one attempt and commit it, so a later rollback cannot undo the count."""
    window = get_settings().rate_window_minutes * 60
    now = datetime.now(UTC)
    start = datetime.fromtimestamp(now.timestamp() // window * window, UTC)
    key = _key(scope, identifier)
    count = await db.scalar(
        insert(RateLimit)
        .values(key=key, window_start=start, count=1)
        .on_conflict_do_update(
            index_elements=["key", "window_start"], set_={"count": RateLimit.count + 1}
        )
        .returning(RateLimit.count)
    )
    if count == 1:  # cheap housekeeping on the first hit of each window
        await db.execute(
            delete(RateLimit).where(RateLimit.window_start < start - timedelta(seconds=window))
        )
    await db.commit()
    if count is not None and count > limit:
        raise RateLimitedError(int((start + timedelta(seconds=window) - now).total_seconds()) + 1)

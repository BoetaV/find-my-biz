"""The owner's own links for Facebook, WhatsApp and paper. Each one shows what it brings in.

They are campaigns without dates or money, so clicks, leads and bookings are counted the same way.
"""

import io
import uuid
from datetime import date

import segno
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import local_today, utc_now
from app.core.config import get_settings
from app.models import (
    Business,
    BusinessStatus,
    Campaign,
    CampaignKind,
    CampaignStatus,
    Channel,
)
from app.models.marketing import new_code
from app.schemas.marketing import LinkOut
from app.services import tracking
from app.services.businesses import NotFoundError, RuleError

# In the order they are shown. The names stand in the owner's results.
NAMES = {
    Channel.facebook: "Your Facebook page",
    Channel.whatsapp: "Your WhatsApp groups and status",
    Channel.qr: "Your QR code",
}
_FOREVER = date(2100, 1, 1)


async def _rows(db: AsyncSession, business: Business) -> dict[str, Campaign]:
    rows = await db.scalars(
        select(Campaign).where(
            Campaign.business_id == business.id, Campaign.kind == CampaignKind.link
        )
    )
    return {row.channel: row for row in rows}


def _page(business: Business, code: str) -> str:
    return f"{get_settings().site_url.rstrip('/')}/b/{business.slug}?c={code}"


async def own_links(db: AsyncSession, business: Business) -> list[LinkOut]:
    """Makes the links the first time. After that their codes never change."""
    if business.status != BusinessStatus.active:
        raise RuleError("Your links work once your listing is live")
    rows = await _rows(db, business)
    if missing := [channel for channel in NAMES if channel not in rows]:
        await db.execute(
            insert(Campaign)
            .values(
                [
                    {
                        "id": uuid.uuid4(),
                        "business_id": business.id,
                        "name": NAMES[channel],
                        "channel": channel,
                        "kind": CampaignKind.link,
                        "code": new_code(),
                        "starts_on": local_today(),
                        "ends_on": _FOREVER,
                        "status": CampaignStatus.approved,
                        "approved_at": utc_now(),
                    }
                    for channel in missing
                ]
            )
            .on_conflict_do_nothing()  # two tabs opened at the same moment
        )
        await db.commit()
        rows = await _rows(db, business)
    counts = await tracking.count_by_campaign(db, [row.id for row in rows.values()])
    site = get_settings().site_url.rstrip("/")
    return [
        LinkOut(
            channel=channel,
            code=row.code,
            page_url=_page(business, row.code),
            whatsapp_url=f"{site}/w/{business.slug}?c={row.code}"
            if business.whatsapp_phone
            else None,
            **counts[row.id],
        )
        for channel in NAMES
        if (row := rows.get(channel))
    ]


async def qr_code(db: AsyncSession, business: Business) -> bytes:
    """A black and white picture that also prints well on paper."""
    row = (await _rows(db, business)).get(Channel.qr)
    if row is None:
        raise NotFoundError
    out = io.BytesIO()
    segno.make(_page(business, row.code), error="m", micro=False).save(
        out, kind="svg", scale=8, border=4, light="#ffffff"
    )
    return out.getvalue()

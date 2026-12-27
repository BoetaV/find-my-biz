"""The picture that Facebook and WhatsApp show above a link to a business page."""

import asyncio
import io
import uuid

from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.storage import get_storage
from app.models import Business, BusinessStatus
from app.services.businesses import NotFoundError

SIZE = (1200, 630)
_BLUE = (20, 56, 166)  # --primary in frontend/app/globals.css
_MARGIN = 60


def _place(canvas: Image.Image, photo_id: uuid.UUID, box: tuple[int, int, int, int]) -> None:
    """Fit a picture in the middle of a box, whole and never cut off."""
    path = get_storage().path(photo_id)
    if path is None:
        return
    left, top, right, bottom = box
    with Image.open(path) as source:
        picture = source.convert("RGBA")
    scale = min((right - left) / picture.width, (bottom - top) / picture.height)
    picture = picture.resize(
        (max(1, round(picture.width * scale)), max(1, round(picture.height * scale))),
        Image.Resampling.LANCZOS,
    )
    spot = ((left + right - picture.width) // 2, (top + bottom - picture.height) // 2)
    canvas.paste(picture, spot, picture)


def _draw(logo: uuid.UUID, picture: uuid.UUID | None) -> bytes:
    width, height = SIZE
    canvas = Image.new("RGB", SIZE, "white")
    split = width // 2 + 20 if picture else width
    _place(canvas, logo, (_MARGIN, _MARGIN, split - _MARGIN, height - _MARGIN))
    if picture:
        canvas.paste(_BLUE, (split, 0, width, height))
        _place(canvas, picture, (split + 40, _MARGIN, width - 40, height - _MARGIN))
    else:
        canvas.paste(_BLUE, (0, height - 24, width, height))
    out = io.BytesIO()
    canvas.save(out, "JPEG", quality=88)
    return out.getvalue()


async def make(db: AsyncSession, slug: str) -> bytes:
    business = await db.scalar(
        select(Business).where(Business.slug == slug, Business.status == BusinessStatus.active)
    )
    if business is None or business.logo is None:
        raise NotFoundError
    pictures = sorted(
        (s for s in business.services if s.photo_id), key=lambda s: (not s.featured, s.position)
    )
    return await asyncio.to_thread(
        _draw, business.logo.id, pictures[0].photo_id if pictures else None
    )

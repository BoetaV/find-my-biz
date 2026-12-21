import asyncio
import io
import uuid

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.integrations.storage import get_storage
from app.models import Photo, User
from app.services.businesses import NotFoundError, RuleError, for_owner, log

MAX_PIXELS = 50_000_000
MAX_SIDE = 1600


def to_webp(data: bytes) -> tuple[bytes, int, int]:
    """Decode and re-encode, so only real images are kept and GPS data is dropped."""
    try:
        with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as source:
            if source.width * source.height > MAX_PIXELS:
                raise RuleError("That photo is too large. Try a smaller one")
            image = ImageOps.exif_transpose(source).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise RuleError("Choose a JPG, PNG or WebP photo") from exc
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    image.info.clear()
    out = io.BytesIO()
    image.save(out, "WEBP", quality=80)
    return out.getvalue(), image.width, image.height


async def add(db: AsyncSession, owner: User, data: bytes) -> Photo:
    webp, width, height = await asyncio.to_thread(to_webp, data)
    business = await for_owner(db, owner.id, lock=True)
    if business is None:
        raise NotFoundError
    if len(business.photos) >= get_settings().max_photos:
        raise RuleError(f"You can add up to {get_settings().max_photos} photos")
    photo = Photo(id=uuid.uuid4(), business_id=business.id, width=width, height=height)
    db.add(photo)
    log(db, owner, "photo.added", business, photo=str(photo.id))
    await db.flush()
    await asyncio.to_thread(get_storage().save, photo.id, webp)
    await db.commit()
    return photo


async def remove(db: AsyncSession, owner: User, photo_id: uuid.UUID) -> None:
    business = await for_owner(db, owner.id, lock=True)
    photo = next((p for p in business.photos if p.id == photo_id), None) if business else None
    if business is None or photo is None:
        raise NotFoundError
    business.photos.remove(photo)
    log(db, owner, "photo.removed", business, photo=str(photo_id))
    await db.commit()
    await asyncio.to_thread(get_storage().delete, photo_id)

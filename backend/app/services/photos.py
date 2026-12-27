import asyncio
import io
import uuid

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.integrations.storage import get_storage
from app.models import Photo, PhotoKind, Service, User
from app.services.businesses import NotFoundError, RuleError, for_owner, log

MAX_PIXELS = 50_000_000
MAX_SIDE = 1600


def to_webp(data: bytes, *, see_through: bool = False) -> tuple[bytes, int, int]:
    """Decode and re-encode, so only real images are kept and GPS data is dropped."""
    try:
        with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as source:
            if source.width * source.height > MAX_PIXELS:
                raise RuleError("That photo is too large. Try a smaller one")
            image = ImageOps.exif_transpose(source)
            # A logo or a cut-out picture keeps its clear background.
            clear = see_through and image.has_transparency_data
            image = image.convert("RGBA" if clear else "RGB")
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


# --- The logo, the price list and the pictures of services ---


async def set_picture(
    db: AsyncSession,
    owner: User,
    kind: PhotoKind,
    data: bytes | None,
    service_id: uuid.UUID | None = None,
) -> Photo | None:
    """Put a picture in its place, or empty that place when `data` is None."""
    made = await asyncio.to_thread(to_webp, data, see_through=True) if data is not None else None
    business = await for_owner(db, owner.id, lock=True)
    if business is None:
        raise NotFoundError
    service: Service | None = None
    if kind is PhotoKind.service:
        service = next((s for s in business.services if s.id == service_id), None)
        if service is None:
            raise NotFoundError
        old = service.photo
        service.photo = None
    else:
        old = await db.scalar(
            select(Photo).where(Photo.business_id == business.id, Photo.kind == kind)
        )
    await db.flush()
    if old:
        await db.delete(old)
        await db.flush()
    photo = None
    if made:
        webp, width, height = made
        photo = Photo(
            id=uuid.uuid4(), business_id=business.id, width=width, height=height, kind=kind
        )
        db.add(photo)
        if service:
            service.photo = photo
        await db.flush()
        await asyncio.to_thread(get_storage().save, photo.id, webp)
    log(db, owner, f"{kind}.{'saved' if photo else 'removed'}", business)
    old_id = old.id if old else None
    await db.commit()
    if old_id:
        await asyncio.to_thread(get_storage().delete, old_id)
    return photo

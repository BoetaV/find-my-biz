"""Ivan's business, to show him Khangela before it is live. Never runs in production.

python -m app.demo           adds the business, or leaves it as Ivan has edited it
python -m app.demo --clear   removes its bookings, leads and clicks after a rehearsal

It goes through the same steps as a real sign-up: profile, sending it in, and approval.
"""

import asyncio
import os
import sys
from datetime import time
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_engine, get_sessionmaker
from app.models import (
    Booking,
    Business,
    BusinessStatus,
    ClickEvent,
    Lead,
    PhotoKind,
    PriceType,
    Review,
    Role,
    Trade,
    TradeService,
    User,
)
from app.schemas.business import HoursIn, ProfileIn, ServiceIn
from app.seed import demo_user
from app.services import businesses, links, photos

PICTURES = Path(__file__).resolve().parent.parent / "private" / "demo" / "ivan"
EMAIL = "ivan@demo.example"
NAME = "Ivan's Refrigeration and Air-Conditioning Services"
# From his own advert. The towns and hours are samples until he gives his own.
DESCRIPTION = (
    "Keeping you cool and comfortable. We service, repair and install aircons, beverage coolers, "
    "cold rooms and freezer rooms.\n\nPrices per hour leave out parts. Subcontracting also leaves "
    "out travel. Prices can change with supplier prices and stock."
)
TOWNS = ["gqeberha", "kariega", "despatch"]
# Name, price in cents, per hour, minutes, picture. Without a price it is by quote.
SERVICES: list[tuple[str, int | None, bool, int, str | None]] = [
    ("Supply and install new aircon", 825_000, False, 240, "aircon-set.webp"),
    ("Service aircon", 35_000, False, 60, "aircon.webp"),
    ("Service beverage cooler", 48_000, False, 90, "coolers.webp"),
    ("Service cold room or freezer room", 65_000, False, 120, "cold-room.webp"),
    ("Repair cold room or display fridge", 39_000, True, 120, None),
    ("General maintenance", None, False, 60, None),
    ("Subcontracting for other contractors", 35_000, True, 240, None),
]


async def _profile(db: AsyncSession, phone: str) -> ProfileIn:
    listed = {
        row.name: row.id
        for row in await db.scalars(
            select(TradeService)
            .join(Trade, Trade.id == TradeService.trade_id)
            .where(Trade.slug == "aircon-refrigeration")
        )
    }
    return ProfileIn(
        name=NAME,
        description=DESCRIPTION,
        whatsapp_phone=phone,
        trade="aircon-refrigeration",
        second_trade="general-maintenance",
        areas=TOWNS,
        services=[
            ServiceIn(
                trade_service_id=listed.get(name),
                name=name,
                price_type=PriceType.starting if cents else PriceType.quote,
                price_cents=cents,
                per_hour=per_hour,
                duration_minutes=minutes,
                featured=position == 0,
            )
            for position, (name, cents, per_hour, minutes, _) in enumerate(SERVICES)
        ],
        hours=[
            *(HoursIn(weekday=day, opens=time(8), closes=time(17)) for day in range(5)),
            HoursIn(weekday=5, opens=time(8), closes=time(13)),
        ],
    )


async def add(db: AsyncSession, password: str, phone: str) -> Business:
    admin = await demo_user(db, "admin@demo.example", "Demo Admin", Role.admin, password)
    owner = await demo_user(db, EMAIL, "Ivan", Role.owner, password)
    await db.commit()
    business = await businesses.for_owner(db, owner.id)
    if business is None:
        business = await businesses.save_profile(db, owner, await _profile(db, phone))
        await businesses.submit(db, owner)
        await businesses.change_status(db, admin, business.id, BusinessStatus.active, "")
        await businesses.decide_second_trade(db, admin, business.id, approved=True)
        for kind, file in ((PhotoKind.logo, "logo.webp"), (PhotoKind.flyer, "flyer.jpg")):
            await photos.set_picture(db, owner, kind, _read(file))
        for service, (*_, picture) in zip(list(business.services), SERVICES, strict=True):
            if picture:
                await photos.set_picture(db, owner, PhotoKind.service, _read(picture), service.id)
    await links.own_links(db, business)
    return business


def _read(name: str) -> bytes:
    return (PICTURES / name).read_bytes()


async def clear(db: AsyncSession) -> None:
    """Only what people did on this one page. The profile, pictures and link codes stay."""
    ivan = (
        select(Business.id)
        .join(User, User.id == Business.owner_id)
        .where(User.email == EMAIL)
        .scalar_subquery()
    )
    for table in (Review, Booking, Lead, ClickEvent):
        await db.execute(delete(table).where(table.business_id == ivan))
    await db.commit()


async def main(clearing: bool) -> None:
    password = os.environ.get("SEED_DEMO_PASSWORD")
    phone = os.environ.get("DEMO_WHATSAPP")
    if get_settings().is_production:
        sys.exit("This is only for a demo, never for the live site")
    if not password or not phone:
        sys.exit("Set SEED_DEMO_PASSWORD and DEMO_WHATSAPP in .env first")
    async with get_sessionmaker()() as db:
        if clearing:
            await clear(db)
            print("Removed the bookings, leads and clicks of the demo business")
        else:
            business = await add(db, password, phone)
            print(f"Ready: /b/{business.slug}, owner {EMAIL}")
    await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main("--clear" in sys.argv))

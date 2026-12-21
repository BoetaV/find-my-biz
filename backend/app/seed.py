"""Load reference data. Safe to run again: it updates rows by slug and never deletes."""

import asyncio
import os
from datetime import time

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_engine, get_sessionmaker
from app.core.security import hash_password
from app.core.text import slugify
from app.models import (
    AvailabilityRule,
    Business,
    Place,
    Role,
    Service,
    Trade,
    TradeCategory,
    User,
)
from app.seed_data import DEMO_BUSINESSES, DISTRICTS, PROVINCE, TRADES


async def seed_trades(db: AsyncSession) -> None:
    for position, (category_name, names) in enumerate(TRADES.items()):
        slug = slugify(category_name)
        category = await db.scalar(select(TradeCategory).where(TradeCategory.slug == slug))
        if category is None:
            category = TradeCategory(slug=slug, name=category_name, position=position)
            db.add(category)
            await db.flush()
        for trade_position, name in enumerate(names):
            # Admins can edit trades, so an existing row is left as it is.
            if await db.scalar(select(Trade.id).where(Trade.slug == slugify(name))) is None:
                db.add(
                    Trade(
                        category_id=category.id,
                        slug=slugify(name),
                        name=name,
                        position=trade_position,
                    )
                )


async def _place(
    db: AsyncSession, slug: str, name: str, kind: str, parent: Place | None, aliases: list[str]
) -> Place:
    place = await db.scalar(select(Place).where(Place.slug == slug))
    if place is None:
        place = Place(slug=slug)
        db.add(place)
    place.name, place.kind, place.aliases = name, kind, aliases
    place.parent_id = parent.id if parent else None
    place.search_text = " | ".join([name, *aliases]).lower()
    await db.flush()
    return place


async def seed_places(db: AsyncSession) -> None:
    province = await _place(db, slugify(PROVINCE), PROVINCE, "province", None, [])
    for district_name, kind, towns in DISTRICTS:
        district = await _place(db, slugify(district_name), district_name, kind, province, [])
        for town_name, aliases, suburbs in towns:
            town = await _place(db, slugify(town_name), town_name, "town", district, aliases)
            for suburb in suburbs:
                await _place(db, f"{town.slug}-{slugify(suburb)}", suburb, "suburb", town, [])


async def _demo_user(db: AsyncSession, email: str, name: str, role: Role, password: str) -> User:
    user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            email=email,
            name=name,
            role=role,
            phone="+27410000000",
            password_hash=hash_password(password),
        )
        db.add(user)
        await db.flush()
    return user


async def seed_demo(db: AsyncSession, password: str) -> None:
    await _demo_user(db, "admin@demo.example", "Demo Admin", Role.admin, password)
    for number, demo in enumerate(DEMO_BUSINESSES, start=1):
        name, trades, places, status, services = demo
        owner = await _demo_user(
            db, f"owner{number}@demo.example", f"Demo Owner {number}", Role.owner, password
        )
        business = await db.scalar(select(Business).where(Business.owner_id == owner.id))
        if business is None:
            business = Business(
                owner_id=owner.id,
                slug=slugify(name),
                name=name,
                status=status,
                is_demo=True,
                trades=list(await db.scalars(select(Trade).where(Trade.slug.in_(trades)))),
                areas=list(await db.scalars(select(Place).where(Place.slug.in_(places)))),
                services=[],
                hours=[],
            )
            db.add(business)
        if business.is_demo and not business.services and not business.hours:
            business.description = "Demo listing. This is not a real business."
            business.services = [
                Service(name=service, price_type=kind, price_cents=cents, position=position)
                for position, (service, kind, cents) in enumerate(services)
            ]
            business.hours = [
                AvailabilityRule(weekday=day, opens=time(8), closes=time(17)) for day in range(5)
            ]


async def main() -> None:
    password = os.environ.get("SEED_DEMO_PASSWORD")
    async with get_sessionmaker()() as db:
        await seed_trades(db)
        await seed_places(db)
        print("Seeded trades and places")
        if get_settings().is_production or not password:
            print("Skipped demo accounts (production, or SEED_DEMO_PASSWORD is not set)")
        else:
            await seed_demo(db, password)
            print("Seeded demo accounts and businesses")
        await db.commit()
    await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())

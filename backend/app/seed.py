"""Load reference data. Safe to run again: it updates rows by slug and never deletes."""

import asyncio
import os
from datetime import time

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_engine, get_sessionmaker
from app.core.security import hash_password, verify_password
from app.core.text import slugify
from app.models import (
    AvailabilityRule,
    Business,
    Place,
    Role,
    Service,
    Trade,
    TradeCategory,
    TradeService,
    User,
    UserSession,
)
from app.seed_data import DEMO_BUSINESSES, DISTRICTS, PROVINCE, SERVICES, TRADES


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
            trade = await db.scalar(select(Trade).where(Trade.slug == slugify(name)))
            if trade is None:
                trade = Trade(
                    category_id=category.id,
                    slug=slugify(name),
                    name=name,
                    position=trade_position,
                )
                db.add(trade)
                await db.flush()
            known = set(
                await db.scalars(select(TradeService.slug).where(TradeService.trade_id == trade.id))
            )
            db.add_all(
                TradeService(trade_id=trade.id, slug=slugify(job), name=job, position=number)
                for number, job in enumerate(SERVICES[name])
                if slugify(job) not in known
            )
    await db.flush()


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


async def demo_user(db: AsyncSession, email: str, name: str, role: Role, password: str) -> User:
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
    elif not verify_password(password, user.password_hash):
        # The password in .env has changed. Whoever still knows the old one is signed out.
        user.password_hash = hash_password(password)
        await db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    return user


async def seed_demo(db: AsyncSession, password: str) -> None:
    await demo_user(db, "admin@demo.example", "Demo Admin", Role.admin, password)
    for number, demo in enumerate(DEMO_BUSINESSES, start=1):
        name, trades, places, status, services = demo
        owner = await demo_user(
            db, f"owner{number}@demo.example", f"Demo Owner {number}", Role.owner, password
        )
        business = await db.scalar(select(Business).where(Business.owner_id == owner.id))
        rows = {t.slug: t for t in await db.scalars(select(Trade).where(Trade.slug.in_(trades)))}
        main, *others = [rows[slug] for slug in trades]
        if business is None:
            business = Business(
                owner_id=owner.id,
                slug=slugify(name),
                name=name,
                status=status,
                is_demo=True,
                main_trade=main,
                second_trade=others[0] if others else None,
                second_trade_status="pending" if others else None,
                trades=[main],
                areas=list(await db.scalars(select(Place).where(Place.slug.in_(places)))),
                services=[],
                hours=[],
            )
            db.add(business)
        listed = {
            row.name: row.id
            for row in await db.scalars(
                select(TradeService).where(TradeService.trade_id == main.id)
            )
        }
        # Older demo businesses have services without a link to the list.
        if business.is_demo and not any(s.trade_service_id for s in business.services):
            business.description = "Demo listing. This is not a real business."
            business.services = [
                Service(
                    trade_service_id=listed[service],
                    name=service,
                    price_type=kind,
                    price_cents=cents,
                    position=position,
                )
                for position, (service, kind, cents) in enumerate(services)
            ]
        if business.is_demo and not business.hours:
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

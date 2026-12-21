import uuid
from collections.abc import Sequence

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models import Business, Place, Trade, TradeCategory
from app.schemas.catalog import PlaceOut


async def list_trades(db: AsyncSession) -> Sequence[TradeCategory]:
    return (
        await db.scalars(
            select(TradeCategory)
            .options(selectinload(TradeCategory.trades.and_(Trade.is_active)))
            .order_by(TradeCategory.position)
        )
    ).all()


async def search_places(db: AsyncSession, query: str, limit: int) -> list[PlaceOut]:
    """Match current names, former names and small typing mistakes."""
    q = " ".join(query.lower().split())
    similarity = func.word_similarity(q, Place.search_text)
    contains = Place.search_text.contains(q, autoescape=True)
    places = await db.scalars(
        select(Place)
        .options(joinedload(Place.parent))
        .where(Place.kind.in_(("town", "suburb")), contains | (similarity > 0.5))
        .order_by(
            case((Place.search_text.startswith(q, autoescape=True), 0), (contains, 1), else_=2),
            case((Place.kind == "town", 0), else_=1),
            similarity.desc(),
            Place.name,
        )
        .limit(limit)
    )
    return [
        PlaceOut(
            slug=p.slug,
            name=p.name,
            kind=p.kind,
            aliases=p.aliases,
            parent_name=p.parent.name if p.parent else None,
        )
        for p in places
    ]


async def business_for_owner(db: AsyncSession, owner_id: uuid.UUID) -> Business | None:
    business: Business | None = await db.scalar(
        select(Business).where(Business.owner_id == owner_id)
    )
    return business


async def list_businesses(db: AsyncSession, limit: int, offset: int) -> Sequence[Business]:
    return (
        await db.scalars(
            select(Business).order_by(Business.name, Business.id).limit(limit).offset(offset)
        )
    ).all()

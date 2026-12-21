from collections.abc import Sequence

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models import Place, Trade, TradeCategory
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
    return [place_out(p) for p in places]


def place_out(place: Place) -> PlaceOut:
    """Needs `place.parent` to be loaded."""
    return PlaceOut(
        slug=place.slug,
        name=place.name,
        kind=place.kind,
        aliases=place.aliases,
        parent_name=place.parent.name if place.parent else None,
    )


async def list_places(db: AsyncSession) -> list[PlaceOut]:
    places = await db.scalars(
        select(Place)
        .options(joinedload(Place.parent))
        .where(Place.kind.in_(("town", "suburb")))
        .order_by(Place.kind.desc(), Place.name)
    )
    return [place_out(p) for p in places]

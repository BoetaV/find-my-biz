import uuid
from collections.abc import Sequence

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.core.text import slugify
from app.models import AuditLog, Business, Place, Service, Trade, TradeCategory, TradeService, User
from app.schemas.business import TradeServiceIn
from app.schemas.catalog import PlaceOut
from app.services.businesses import RuleError


async def list_trades(db: AsyncSession) -> Sequence[TradeCategory]:
    return (
        await db.scalars(
            select(TradeCategory)
            .options(
                selectinload(TradeCategory.trades.and_(Trade.is_active)).selectinload(
                    Trade.services.and_(TradeService.is_active)
                )
            )
            .order_by(TradeCategory.position)
        )
    ).all()


async def add_service(db: AsyncSession, admin: User, data: TradeServiceIn) -> TradeService:
    """Put a service that owners typed themselves on the list, and link theirs to it."""
    # Locked, so two admins cannot add the same one.
    trade = await db.scalar(
        select(Trade).where(Trade.slug == data.trade, Trade.is_active).with_for_update()
    )
    slug = slugify(data.name)[:80]
    if trade is None or not slug:
        raise RuleError("Choose a trade from the list, and a name with letters")
    row: TradeService | None = await db.scalar(
        select(TradeService).where(TradeService.trade_id == trade.id, TradeService.slug == slug)
    )
    if row is None:
        last = await db.scalar(
            select(func.max(TradeService.position)).where(TradeService.trade_id == trade.id)
        )
        row = TradeService(
            trade_id=trade.id, slug=slug, name=data.name, position=0 if last is None else last + 1
        )
        db.add(row)
    row.is_active = True
    await db.flush()
    have_it = set(
        await db.scalars(select(Service.business_id).where(Service.trade_service_id == row.id))
    )
    typed = await db.scalars(
        select(Service)
        .join(Business, Business.id == Service.business_id)
        .where(
            Business.main_trade_id == trade.id,
            Service.trade_service_id.is_(None),
            func.lower(Service.name) == data.name.lower(),
        )
        .order_by(Service.position)
    )
    for service in typed:
        if service.business_id not in have_it:  # a business has each listed service once
            have_it.add(service.business_id)
            service.trade_service_id, service.name = row.id, row.name
    db.add(
        AuditLog(
            actor_id=admin.id,
            action="trade_service.added",
            entity_type="trade_service",
            entity_id=str(row.id),
            detail={"trade": trade.slug, "name": row.name},
        )
    )
    await db.commit()
    return row


# Where a customer can say they are. Owners can also choose a whole metro, district or province.
SEARCHABLE = ("town", "suburb")


async def provinces(db: AsyncSession) -> dict[uuid.UUID, str]:
    """The slug of the province of every place. The table is small, so it is read at once."""
    rows = (await db.execute(select(Place.id, Place.parent_id, Place.slug))).all()
    parent = {row.id: row.parent_id for row in rows}
    slug = {row.id: row.slug for row in rows}
    found: dict[uuid.UUID, str] = {}
    for place_id in parent:
        top = place_id
        while parent[top] is not None:
            top = parent[top]
        found[place_id] = slug[top]
    return found


async def search_places(
    db: AsyncSession, query: str, limit: int, province: str | None = None
) -> list[PlaceOut]:
    """Match current names, former names and small typing mistakes."""
    q = " ".join(query.lower().split())
    within = await provinces(db)
    inside = [i for i, p in within.items() if province is None or p == province]
    similarity = func.word_similarity(q, Place.search_text)
    contains = Place.search_text.contains(q, autoescape=True)
    places = await db.scalars(
        select(Place)
        .options(joinedload(Place.parent))
        .where(Place.kind.in_(SEARCHABLE), Place.id.in_(inside), contains | (similarity > 0.5))
        .order_by(
            case((Place.search_text.startswith(q, autoescape=True), 0), (contains, 1), else_=2),
            case((Place.kind == "town", 0), else_=1),
            similarity.desc(),
            Place.name,
        )
        .limit(limit)
    )
    return [place_out(p, within) for p in places]


def place_out(place: Place, within: dict[uuid.UUID, str] | None = None) -> PlaceOut:
    """Needs `place.parent` to be loaded."""
    return PlaceOut(
        slug=place.slug,
        name=place.name,
        kind=place.kind,
        aliases=place.aliases,
        parent_name=place.parent.name if place.parent else None,
        parent_slug=place.parent.slug if place.parent else None,
        province=within.get(place.id) if within else None,
    )


async def list_places(db: AsyncSession) -> list[PlaceOut]:
    places = await db.scalars(
        select(Place).options(joinedload(Place.parent)).order_by(Place.kind.desc(), Place.name)
    )
    within = await provinces(db)
    return [place_out(p, within) for p in places]

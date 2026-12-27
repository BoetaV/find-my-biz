"""What the public can see. Every query here is limited to active businesses."""

import uuid

from sqlalchemy import ColumnElement, String, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, joinedload

from app.core.clock import LOCAL, local_today
from app.models import (
    Business,
    BusinessStatus,
    Place,
    Service,
    Trade,
    TradeService,
    VerificationStatus,
)
from app.models.business import business_trades, service_areas
from app.schemas.business import (
    BusinessCard,
    PhotoOut,
    PublicBusinessOut,
    RatingOut,
    SearchOut,
    ServiceOut,
    SitemapBusiness,
    SitemapOut,
    SitemapPage,
    VerifiedOut,
)
from app.schemas.catalog import PlaceRef, TradeOut, TradeServiceOut
from app.services import reviews, whatsapp
from app.services.businesses import NotFoundError
from app.services.catalog import place_out

_active = Business.status == BusinessStatus.active


def _verified(business: Business) -> list[VerifiedOut]:
    return [
        VerifiedOut.model_validate(
            {"type": r.type, "checked_on": r.checked_at.astimezone(LOCAL).date()}
        )
        for r in business.registrations
        if r.status == VerificationStatus.verified
        and r.checked_at
        and r.expires_on
        and r.expires_on >= local_today()
    ]


def _card(
    business: Business, rating: RatingOut | None, wanted: TradeService | None
) -> BusinessCard:
    service = next(
        (s for s in business.services if wanted and s.trade_service_id == wanted.id), None
    )
    # A price per hour is not the price of a job, so "from" leaves it out.
    prices = [s.price_cents for s in business.services if s.price_cents and not s.per_hour]
    return BusinessCard(
        slug=business.slug,
        name=business.name,
        is_demo=business.is_demo,
        areas=[a.name for a in business.areas],
        photo=PhotoOut.model_validate(business.photos[0]) if business.photos else None,
        logo=PhotoOut.model_validate(business.logo) if business.logo else None,
        whatsapp_phone=business.whatsapp_phone,
        from_price_cents=min(prices, default=None),
        service=ServiceOut.model_validate(service) if service else None,
        verified=_verified(business),
        rating=rating,
    )


async def get_public(db: AsyncSession, slug: str) -> PublicBusinessOut:
    business = await db.scalar(select(Business).where(Business.slug == slug, _active))
    if business is None:
        raise NotFoundError
    fields = set(PublicBusinessOut.model_fields) - {
        "verified",
        "rating",
        "reviews",
        "whatsapp_updates",
    }
    return PublicBusinessOut.model_validate(
        {
            **{f: getattr(business, f) for f in fields},
            "verified": _verified(business),
            "rating": (await reviews.ratings(db, [business.id])).get(business.id),
            "reviews": await reviews.newest(db, business),
            "whatsapp_updates": whatsapp.offered(business),
        }
    )


def _local(place: Place) -> ColumnElement[bool]:
    """A town also matches its suburbs, and a suburb also matches its town."""
    related = (Place.id == place.id) | (Place.parent_id == place.id)
    if place.kind == "suburb":
        related = related | (Place.id == place.parent_id)
    return Business.areas.any(related)


async def _serves(db: AsyncSession, place: Place) -> ColumnElement[bool]:
    """Local businesses, and those that work in the whole metro, district or province."""
    wider: list[uuid.UUID] = []
    parent_id = place.parent_id
    while parent_id is not None:
        wider.append(parent_id)
        parent_id = await db.scalar(select(Place.parent_id).where(Place.id == parent_id))
    return _local(place) | Business.areas.any(Place.id.in_(wider))


async def search(
    db: AsyncSession,
    trade_slug: str,
    place_slug: str,
    service_slug: str | None,
    limit: int,
    offset: int,
) -> SearchOut:
    trade = await db.scalar(select(Trade).where(Trade.slug == trade_slug, Trade.is_active))
    place = await db.scalar(
        select(Place)
        .options(joinedload(Place.parent))
        .where(Place.slug == place_slug, Place.kind.in_(("town", "suburb")))
    )
    if trade is None or place is None:
        raise NotFoundError
    matches = [_active, Business.trades.any(Trade.id == trade.id), await _serves(db, place)]
    offered = await db.scalars(
        select(TradeService)
        .where(
            TradeService.trade_id == trade.id,
            TradeService.is_active,
            TradeService.id.in_(
                select(Service.trade_service_id)
                .join(Business, Business.id == Service.business_id)
                .where(*matches)
            ),
        )
        .order_by(TradeService.position, TradeService.name)
    )
    wanted = None
    if service_slug:
        wanted = await db.scalar(
            select(TradeService).where(
                TradeService.trade_id == trade.id,
                TradeService.slug == service_slug,
                TradeService.is_active,
            )
        )
        if wanted is None:
            raise NotFoundError
        matches.append(_offers(wanted))
    total, real = (
        await db.execute(
            select(func.count(), func.count().filter(~Business.is_demo))
            .select_from(Business)
            .where(*matches)
        )
    ).one()
    # Those who chose this town come before those who work in the whole area. Within each, the
    # order changes every day, so no business is always first. It is not a ranking.
    found = await db.scalars(
        select(Business)
        .where(*matches)
        .order_by(
            _local(place).desc(),
            func.md5(cast(Business.id, String) + local_today().isoformat()),
        )
        .limit(limit)
        .offset(offset)
    )
    rows = found.all()
    rating = await reviews.ratings(db, [b.id for b in rows])
    return SearchOut(
        trade=TradeOut.model_validate(trade),
        place=place_out(place),
        service=TradeServiceOut.model_validate(wanted) if wanted else None,
        services=[TradeServiceOut.model_validate(s) for s in offered],
        total=total,
        businesses=[_card(b, rating.get(b.id), wanted) for b in rows],
        nearby=[] if total else await _nearby(db, trade, place, wanted),
        # One page for each trade and town. A choice of service is only a filter on it.
        indexable=wanted is None and place.kind == "town" and real > 0,
    )


def _offers(service: TradeService) -> ColumnElement[bool]:
    return Business.services.any(Service.trade_service_id == service.id)


async def _nearby(
    db: AsyncSession, trade: Trade, place: Place, wanted: TradeService | None
) -> list[PlaceRef]:
    district_id = place.parent_id
    if place.kind == "suburb" and place.parent:
        district_id = place.parent.parent_id
    towns = await db.scalars(
        select(Place)
        .join(service_areas, service_areas.c.place_id == Place.id)
        .join(Business, Business.id == service_areas.c.business_id)
        .join(business_trades, business_trades.c.business_id == Business.id)
        .where(_active, business_trades.c.trade_id == trade.id, Place.kind == "town")
        .where(*([_offers(wanted)] if wanted else []))
        .group_by(Place.id)
        .order_by((Place.parent_id == district_id).desc(), func.count().desc(), Place.name)
        .limit(4)
    )
    return [PlaceRef.model_validate(t) for t in towns]


async def sitemap(db: AsyncSession) -> SitemapOut:
    """Live, real listings and the trade and town pages that have at least one of them."""
    businesses = await db.scalars(
        select(Business).where(_active, ~Business.is_demo).order_by(Business.slug).limit(20_000)
    )
    # A business that serves only a suburb still puts its town page on the map.
    area, town = aliased(Place), aliased(Place)
    rows = await db.execute(
        select(Trade.slug, town.slug)
        .join(business_trades, business_trades.c.trade_id == Trade.id)
        .join(Business, Business.id == business_trades.c.business_id)
        .join(service_areas, service_areas.c.business_id == Business.id)
        .join(area, area.id == service_areas.c.place_id)
        .join(town, or_(town.id == area.id, town.id == area.parent_id) & (town.kind == "town"))
        .where(_active, ~Business.is_demo, Trade.is_active)
        .distinct()
        .order_by(Trade.slug, town.slug)
        .limit(20_000)
    )
    return SitemapOut(
        businesses=[SitemapBusiness.model_validate(b) for b in businesses],
        pages=[SitemapPage(trade=t, place=p) for t, p in rows],
    )

"""What the public can see. Every query here is limited to active businesses."""

from sqlalchemy import ColumnElement, String, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, joinedload

from app.core.clock import LOCAL, local_today
from app.models import Business, BusinessStatus, Place, Trade, VerificationStatus
from app.models.business import business_trades, service_areas
from app.schemas.business import (
    BusinessCard,
    PhotoOut,
    PublicBusinessOut,
    RatingOut,
    SearchOut,
    SitemapBusiness,
    SitemapOut,
    SitemapPage,
    VerifiedOut,
)
from app.schemas.catalog import PlaceRef, TradeOut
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


def _card(business: Business, rating: RatingOut | None) -> BusinessCard:
    prices = [s.price_cents for s in business.services if s.price_cents is not None]
    return BusinessCard(
        slug=business.slug,
        name=business.name,
        is_demo=business.is_demo,
        areas=[a.name for a in business.areas],
        photo=PhotoOut.model_validate(business.photos[0]) if business.photos else None,
        whatsapp_phone=business.whatsapp_phone,
        from_price_cents=min(prices, default=None),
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


def _serves(place: Place) -> ColumnElement[bool]:
    """A town also matches its suburbs, and a suburb also matches its town."""
    related = (Place.id == place.id) | (Place.parent_id == place.id)
    if place.kind == "suburb":
        related = related | (Place.id == place.parent_id)
    return Business.areas.any(related)


async def search(
    db: AsyncSession, trade_slug: str, place_slug: str, limit: int, offset: int
) -> SearchOut:
    trade = await db.scalar(select(Trade).where(Trade.slug == trade_slug, Trade.is_active))
    place = await db.scalar(
        select(Place)
        .options(joinedload(Place.parent))
        .where(Place.slug == place_slug, Place.kind.in_(("town", "suburb")))
    )
    if trade is None or place is None:
        raise NotFoundError
    matches = (_active, Business.trades.any(Trade.id == trade.id), _serves(place))
    total, real = (
        await db.execute(
            select(func.count(), func.count().filter(~Business.is_demo))
            .select_from(Business)
            .where(*matches)
        )
    ).one()
    # The order changes every day, so no business is always first. It is not a ranking.
    found = await db.scalars(
        select(Business)
        .where(*matches)
        .order_by(func.md5(cast(Business.id, String) + local_today().isoformat()))
        .limit(limit)
        .offset(offset)
    )
    rows = found.all()
    rating = await reviews.ratings(db, [b.id for b in rows])
    return SearchOut(
        trade=TradeOut.model_validate(trade),
        place=place_out(place),
        total=total,
        businesses=[_card(b, rating.get(b.id)) for b in rows],
        nearby=[] if total else await _nearby(db, trade, place),
        indexable=place.kind == "town" and real > 0,
    )


async def _nearby(db: AsyncSession, trade: Trade, place: Place) -> list[PlaceRef]:
    district_id = place.parent_id
    if place.kind == "suburb" and place.parent:
        district_id = place.parent.parent_id
    towns = await db.scalars(
        select(Place)
        .join(service_areas, service_areas.c.place_id == Place.id)
        .join(Business, Business.id == service_areas.c.business_id)
        .join(business_trades, business_trades.c.business_id == Business.id)
        .where(_active, business_trades.c.trade_id == trade.id, Place.kind == "town")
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

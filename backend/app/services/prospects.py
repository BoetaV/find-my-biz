"""Businesses we want to sign up. "Do not contact" is permanent."""

import uuid
from collections import Counter
from collections.abc import Iterable
from datetime import timedelta

from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.clock import local_today, utc_now
from app.models import (
    AuditLog,
    Business,
    BusinessStatus,
    Campaign,
    CampaignStatus,
    Place,
    Prospect,
    ProspectConsent,
    ProspectStage,
    SearchMiss,
    SecondTradeStatus,
    Service,
    Trade,
    User,
)
from app.models.business import business_trades, service_areas
from app.models.prospect import OPEN_STAGES, ProspectSource
from app.schemas.prospect import (
    CoverageRow,
    MissedSearch,
    NameCount,
    OverviewOut,
    ProspectIn,
    ProspectOut,
    ProspectPage,
    StageCount,
    TypedService,
)
from app.services import billing_admin, reports, reviews, whatsapp
from app.services.businesses import NotFoundError, RuleError

PILOT_AREA = "nelson-mandela-bay"
CORE_TRADES = (
    "plumbers",
    "electricians",
    "builders",
    "painters",
    "general-maintenance",
    "cleaners",
)
# A starting target: this many live businesses in each core trade before we open the next area.
COVERAGE_TARGET = 5
# Businesses that never answered are forgotten after a year.
KEEP_QUIET_PROSPECTS = timedelta(days=365)
QUIET_STAGES = ("identified", "contacted", "not_now", "declined")

S = ProspectStage
type Coverage = Counter[tuple[uuid.UUID, uuid.UUID]]


async def _coverage(db: AsyncSession) -> Coverage:
    """Live, real businesses for each trade and town. Serving a suburb counts for its town."""
    area, town = aliased(Place), aliased(Place)
    rows = await db.execute(
        select(business_trades.c.trade_id, town.id, func.count(Business.id.distinct()))
        .select_from(Business)
        .join(business_trades, business_trades.c.business_id == Business.id)
        .join(service_areas, service_areas.c.business_id == Business.id)
        .join(area, area.id == service_areas.c.place_id)
        .join(town, or_(town.id == area.id, town.id == area.parent_id) & (town.kind == "town"))
        .where(Business.status == BusinessStatus.active, ~Business.is_demo)
        .group_by(business_trades.c.trade_id, town.id)
    )
    return Counter({(trade, place): number for trade, place, number in rows})


def _score(prospect: Prospect, coverage: Coverage, pilot_id: uuid.UUID | None) -> int:
    return (
        30 * (coverage[prospect.trade_id, prospect.town_id] < COVERAGE_TARGET)
        + 25 * (prospect.town.parent_id == pilot_id)
        + 20 * prospect.is_busy
        + 15 * prospect.no_online_booking
        + 10 * (prospect.source == ProspectSource.referral)
    )


async def _out(db: AsyncSession, rows: Iterable[Prospect]) -> list[ProspectOut]:
    coverage = await _coverage(db)
    pilot_id = await db.scalar(select(Place.id).where(Place.slug == PILOT_AREA))
    fields = set(ProspectOut.model_fields) - {"score", "is_due"}
    return [
        ProspectOut.model_validate(
            {
                **{field: getattr(row, field) for field in fields},
                "score": _score(row, coverage, pilot_id),
                "is_due": row.stage in OPEN_STAGES
                and row.next_action_on is not None
                and row.next_action_on <= local_today(),
            }
        )
        for row in rows
    ]


async def list_prospects(
    db: AsyncSession, stage: ProspectStage | None, due: bool, limit: int, offset: int
) -> ProspectPage:
    where = []
    if stage:
        where.append(Prospect.stage == stage)
    if due:
        where += [Prospect.stage.in_(OPEN_STAGES), Prospect.next_action_on <= local_today()]
    total = await db.scalar(select(func.count()).select_from(Prospect).where(*where))
    rows = await db.scalars(
        select(Prospect)
        .where(*where)
        .order_by(Prospect.next_action_on.asc().nulls_last(), Prospect.created_at, Prospect.id)
        .limit(limit)
        .offset(offset)
    )
    return ProspectPage(total=total or 0, items=await _out(db, rows.all()))


def _check_consent(old: str, new: ProspectConsent) -> None:
    """We may ask once. After that, only they can change their mind."""
    if old == new:
        return
    if new is ProspectConsent.asked and old != ProspectConsent.unknown:
        raise RuleError("We may ask for consent only once")
    if new is ProspectConsent.unknown:
        raise RuleError("Keep what was recorded about their consent")


async def _get(db: AsyncSession, prospect_id: uuid.UUID) -> Prospect:
    prospect: Prospect | None = await db.scalar(
        select(Prospect)
        .where(Prospect.id == prospect_id)
        .with_for_update(of=Prospect)
        .execution_options(populate_existing=True)
    )
    if prospect is None:
        raise NotFoundError
    return prospect


async def save(
    db: AsyncSession, admin: User, data: ProspectIn, prospect_id: uuid.UUID | None = None
) -> ProspectOut:
    prospect = await _get(db, prospect_id) if prospect_id else None
    if prospect and prospect.stage == S.do_not_contact:
        raise RuleError("This business asked us not to contact them. That is permanent")
    trade = await db.scalar(select(Trade).where(Trade.slug == data.trade, Trade.is_active))
    town = await db.scalar(select(Place).where(Place.slug == data.town, Place.kind == "town"))
    if trade is None or town is None:
        raise RuleError("Choose a trade and a town from the list")
    same = await db.scalar(select(Prospect).where(Prospect.phone == data.phone))
    if same and same is not prospect:
        if same.stage == S.do_not_contact:
            raise RuleError("This number asked us not to contact them. Do not add it again")
        raise RuleError(f"This number is already on the list as {same.business_name}")
    old_consent = prospect.consent if prospect else ProspectConsent.unknown
    old_stage = prospect.stage if prospect else None
    _check_consent(old_consent, data.consent)

    if prospect is None:
        prospect = Prospect(id=uuid.uuid4(), follow_up_by_id=admin.id)
    for field, value in data.model_dump(exclude={"trade", "town"}).items():
        setattr(prospect, field, value)
    if data.stage is S.do_not_contact:
        # Keep only what we need to recognise them and stay away.
        prospect.contact_name = prospect.notes = prospect.consent_note = ""
        prospect.consent, prospect.next_action_on = ProspectConsent.refused, None
        prospect.is_busy = prospect.no_online_booking = False
    if prospect.consent != old_consent:
        prospect.consent_on = local_today()
    prospect.trade, prospect.town = trade, town
    db.add(prospect)
    if old_stage != data.stage:
        _log(db, admin, prospect, "prospect.stage", old_stage)
    try:
        await db.commit()
    except IntegrityError as exc:  # the same number was added at the same moment
        raise RuleError("This number was just added. Refresh the page") from exc
    return (await _out(db, [await _get(db, prospect.id)]))[0]


def _log(db: AsyncSession, admin: User, prospect: Prospect, action: str, old: str | None) -> None:
    db.add(
        AuditLog(
            actor_id=admin.id,
            action=action,
            entity_type="prospect",
            entity_id=str(prospect.id),
            detail={"old": old, "new": prospect.stage},
        )
    )


async def remove(db: AsyncSession, admin: User, prospect_id: uuid.UUID) -> None:
    prospect = await _get(db, prospect_id)
    if prospect.stage == S.do_not_contact:
        raise RuleError("Keep this one, so that nobody contacts them by mistake")
    _log(db, admin, prospect, "prospect.removed", prospect.stage)
    await db.delete(prospect)
    await db.commit()


async def forget_quiet(db: AsyncSession) -> None:
    """Privacy rule: do not keep details of businesses that showed no interest for a year."""
    await db.execute(
        delete(Prospect).where(
            Prospect.stage.in_(QUIET_STAGES),
            Prospect.updated_at < utc_now() - KEEP_QUIET_PROSPECTS,
        )
    )


async def overview(db: AsyncSession) -> OverviewOut:
    today = local_today()
    is_open = Prospect.stage.in_(OPEN_STAGES)
    by_stage = await db.execute(select(Prospect.stage, func.count()).group_by(Prospect.stage))
    stages = {stage: number for stage, number in by_stage}
    by_town = await db.execute(
        select(Place.name, func.count())
        .join(Prospect, Prospect.town_id == Place.id)
        .where(is_open)
        .group_by(Place.name)
        .order_by(func.count().desc(), Place.name)
        .limit(20)
    )
    due = await db.scalar(
        select(func.count()).select_from(Prospect).where(is_open, Prospect.next_action_on <= today)
    )
    to_change = await db.scalar(
        select(func.count()).select_from(Campaign).where(Campaign.status == CampaignStatus.changes)
    )
    trades = {t.slug: t for t in await db.scalars(select(Trade).where(Trade.slug.in_(CORE_TRADES)))}
    core = [trades[slug] for slug in CORE_TRADES if slug in trades]
    pilot = aliased(Place)
    towns = await db.scalars(
        select(Place)
        .join(pilot, Place.parent_id == pilot.id)
        .where(pilot.slug == PILOT_AREA, Place.kind == "town")
        .order_by(Place.name)
    )
    coverage = await _coverage(db)
    searches = func.sum(SearchMiss.count)
    missed = await db.execute(
        select(Trade.name, Place.name, searches)
        .select_from(SearchMiss)
        .join(Trade, Trade.id == SearchMiss.trade_id)
        .join(Place, Place.id == SearchMiss.place_id)
        .where(SearchMiss.day > today - timedelta(days=30))
        .group_by(Trade.name, Place.name)
        .order_by(searches.desc(), Trade.name, Place.name)
        .limit(20)
    )
    label = func.min(Service.name)
    users = func.count(Business.id.distinct())
    typed = await db.execute(
        select(Trade.name, Trade.slug, label, users)
        .select_from(Service)
        .join(Business, Business.id == Service.business_id)
        .join(Trade, Trade.id == Business.main_trade_id)
        .where(
            Service.trade_service_id.is_(None),
            Business.status.in_((BusinessStatus.pending, BusinessStatus.active)),
            ~Business.is_demo,
        )
        .group_by(Trade.name, Trade.slug, func.lower(Service.name))
        .order_by(users.desc(), Trade.name, label)
        .limit(30)
    )
    second_trades = await db.scalar(
        select(func.count())
        .select_from(Business)
        .where(Business.second_trade_status == SecondTradeStatus.pending)
    )
    overdue, to_check = await billing_admin.counts(db)
    return OverviewOut(
        due_today=due or 0,
        ads_to_change=to_change or 0,
        reports_to_write=sum(
            row.state != "published" and not row.is_demo
            for row in await reports.list_for_month(db, None)
        ),
        invoices_overdue=overdue,
        payments_to_check=to_check,
        reviews_reported=await reviews.reported_count(db),
        second_trades=second_trades or 0,
        whatsapp=await whatsapp.use(db),
        stages=[StageCount(stage=stage, count=stages.get(stage, 0)) for stage in S],
        towns=[NameCount(name=name, count=number) for name, number in by_town],
        core_trades=[trade.name for trade in core],
        coverage=[
            CoverageRow(town=town.name, counts=[coverage[trade.id, town.id] for trade in core])
            for town in towns
        ],
        coverage_target=COVERAGE_TARGET,
        missed_searches=[
            MissedSearch(trade=trade, place=place, count=number) for trade, place, number in missed
        ],
        typed_services=[
            TypedService(trade=trade, trade_slug=slug, name=name, count=number)
            for trade, slug, name, number in typed
        ],
    )

"""Monthly reports. The numbers come from the records, and weak months are shown as they are."""

import uuid
from datetime import date, timedelta
from typing import Any, Literal

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import local_today, month_start, next_month, utc_now
from app.models import (
    AuditLog,
    Business,
    Campaign,
    CampaignFigures,
    CampaignKind,
    Job,
    Report,
    User,
)
from app.schemas.promotion import (
    AdminReportOut,
    AdSpend,
    ReportAd,
    ReportIn,
    ReportOut,
    ReportRow,
)
from app.services import leads
from app.services.businesses import NotFoundError, RuleError
from app.services.campaigns import cost_per_booking


def last_month() -> date:
    return month_start(month_start(local_today()) - timedelta(days=1))


def _is_over(month: date) -> bool:
    return next_month(month) <= local_today()


async def _find(db: AsyncSession, business_id: uuid.UUID, month: date) -> Report | None:
    report: Report | None = await db.scalar(
        select(Report)
        .where(Report.business_id == business_id, Report.month == month)
        .execution_options(populate_existing=True)
    )
    return report


async def _build(
    db: AsyncSession, business: Business, month: date, report: Report | None
) -> tuple[ReportOut, dict[uuid.UUID, CampaignFigures]]:
    results = await leads.results(db, business, month)
    rows = await db.scalars(
        select(CampaignFigures).where(
            CampaignFigures.month == month,
            CampaignFigures.campaign_id.in_([ad.id for ad in results.campaigns]),
        )
    )
    figures = {row.campaign_id: row for row in rows}
    ads = []
    for ad in results.campaigns:
        row = figures.get(ad.id)
        ads.append(
            ReportAd(
                **dict(ad),
                reach=row.reach if row else None,
                link_clicks=row.link_clicks if row else None,
            )
        )
    out = ReportOut(
        business_name=business.name,
        month=month,
        views=results.views,
        whatsapp_taps=results.whatsapp_taps,
        leads=results.leads,
        bookings=results.bookings,
        ads=ads,
        worked=report.worked if report else "",
        next_change=report.next_change if report else "",
        published_at=report.published_at if report else None,
    )
    return out, figures


# --- Owner ---


async def published_months(db: AsyncSession, business: Business) -> list[date]:
    rows = await db.scalars(
        select(Report.month)
        .where(Report.business_id == business.id, Report.published_at.is_not(None))
        .order_by(Report.month.desc())
    )
    return list(rows)


async def for_owner(db: AsyncSession, business: Business, month: date) -> ReportOut:
    month = month_start(month)
    report = await _find(db, business.id, month)
    if report is None or report.published_at is None:
        raise NotFoundError
    return (await _build(db, business, month, report))[0]


# --- Admin ---


async def for_admin(db: AsyncSession, business_id: uuid.UUID, month: date) -> AdminReportOut:
    month = month_start(month)
    business = await db.get(Business, business_id)
    if business is None:
        raise NotFoundError
    out, figures = await _build(db, business, month, await _find(db, business_id, month))
    spend = sum(row.spend_cents for row in figures.values())
    ad_bookings = sum(ad.bookings for ad in out.ads if ad.kind is CampaignKind.ad)
    return AdminReportOut(
        report=out,
        spend=[
            AdSpend(campaign_id=key, spend_cents=row.spend_cents) for key, row in figures.items()
        ],
        spend_cents=spend,
        ad_bookings=ad_bookings,
        cost_per_booking_cents=cost_per_booking(spend, ad_bookings),
        can_publish=_is_over(month),
    )


async def save(
    db: AsyncSession, admin: User, business_id: uuid.UUID, month: date, data: ReportIn
) -> AdminReportOut:
    month = month_start(month)
    if data.publish and not _is_over(month):
        raise RuleError("Publish a report once its month is over")
    # Locking the business keeps two admins from making or publishing the same report twice.
    business = await db.scalar(
        select(Business).where(Business.id == business_id).with_for_update(key_share=True)
    )
    if business is None:
        raise NotFoundError
    report = await _find(db, business_id, month)
    if report is None:
        report = Report(id=uuid.uuid4(), business_id=business_id, month=month)
        db.add(report)
    report.worked, report.next_change = data.worked, data.next_change
    first_time = data.publish and report.published_at is None
    if first_time:
        report.published_at = utc_now()
    await db.flush()
    if first_time:
        db.add(Job(kind="owner_report_ready", report_id=report.id))
    db.add(
        AuditLog(
            actor_id=admin.id,
            action="report.published" if first_time else "report.saved",
            entity_type="report",
            entity_id=str(report.id),
            detail={"month": str(month), **data.model_dump()},
        )
    )
    await db.commit()
    return await for_admin(db, business_id, month)


async def list_for_month(db: AsyncSession, month: date | None) -> list[ReportRow]:
    """Every business that had an approved ad or post in the month, and any other report."""
    month = month_start(month) if month else last_month()
    ran = select(Campaign.business_id).where(
        Campaign.approved_at.is_not(None),
        Campaign.starts_on < next_month(month),
        Campaign.ends_on >= month,
    )
    rows = await db.execute(
        select(Business.id, Business.name, Business.is_demo, Report.id, Report.published_at)
        .outerjoin(Report, (Report.business_id == Business.id) & (Report.month == month))
        .where(or_(Business.id.in_(ran), Report.id.is_not(None)))
        .order_by(Business.name)
    )

    def state(report_id: Any, published_at: Any) -> Literal["to_write", "draft", "published"]:
        if report_id is None:
            return "to_write"
        return "published" if published_at else "draft"

    return [
        ReportRow(
            business_id=key,
            business_name=name,
            is_demo=is_demo,
            state=state(report_id, published_at),
        )
        for key, name, is_demo, report_id, published_at in rows
    ]

"""Money that businesses paid in for ads. An ad goes out only when its budget is already paid."""

import uuid
from collections.abc import Sequence
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import local_today, month_start, next_month
from app.models import (
    AdMoney,
    Campaign,
    CampaignFigures,
    CampaignKind,
    CampaignStatus,
    Invoice,
    InvoiceStatus,
)
from app.schemas.billing import AdBalance
from app.schemas.promotion import CampaignState
from app.services.businesses import RuleError

S = CampaignStatus


def state_of(campaign: Campaign) -> CampaignState:
    if campaign.status != S.approved:
        return CampaignState(campaign.status)
    today = local_today()
    if campaign.ends_on < today:
        return CampaignState.ended
    return CampaignState.running if campaign.starts_on <= today else CampaignState.planned


def months_run(campaign: Campaign) -> list[date]:
    """The months it ran in so far, so also the months that figures can be entered for."""
    if campaign.approved_at is None:
        return []
    last = min(campaign.ends_on, campaign.stopped_on or date.max, local_today())
    if campaign.starts_on > last:
        return []
    month, months = month_start(campaign.starts_on), []
    while month <= last:
        months.append(month)
        month = next_month(month)
    return months


def _held(campaign: Campaign, spent: dict[date, int]) -> int:
    """What stays aside for one ad. It is let go once the figures of its last month are in."""
    state = state_of(campaign)
    if state in (CampaignState.draft, CampaignState.changes):
        return 0
    if state in (CampaignState.ended, CampaignState.stopped):
        months = months_run(campaign)
        if not months or months[-1] in spent:
            return 0
    return max(0, campaign.budget_cents - sum(spent.values()))


async def balances(db: AsyncSession, ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, AdBalance]:
    credits = await db.execute(
        select(AdMoney.business_id, func.sum(AdMoney.amount_cents))
        .where(AdMoney.business_id.in_(ids))
        .group_by(AdMoney.business_id)
    )
    paid_in = {key: int(total) for key, total in credits}
    ads = (
        await db.scalars(
            select(Campaign).where(Campaign.business_id.in_(ids), Campaign.kind == CampaignKind.ad)
        )
    ).all()
    spent: dict[uuid.UUID, dict[date, int]] = {ad.id: {} for ad in ads}
    figures = await db.execute(
        select(CampaignFigures.campaign_id, CampaignFigures.month, CampaignFigures.spend_cents)
        .join(Campaign, Campaign.id == CampaignFigures.campaign_id)
        .where(Campaign.business_id.in_(ids), Campaign.kind == CampaignKind.ad)
    )
    for campaign_id, month, cents in figures:
        spent.setdefault(campaign_id, {})[month] = cents
    used, held = dict.fromkeys(ids, 0), dict.fromkeys(ids, 0)
    for ad in ads:
        used[ad.business_id] += sum(spent[ad.id].values())
        held[ad.business_id] += _held(ad, spent[ad.id])
    return {
        key: AdBalance(
            paid_in_cents=paid_in.get(key, 0),
            spent_cents=used[key],
            held_cents=held[key],
            available_cents=paid_in.get(key, 0) - used[key] - held[key],
        )
        for key in ids
    }


async def balance(db: AsyncSession, business_id: uuid.UUID) -> AdBalance:
    return (await balances(db, [business_id]))[business_id]


async def refuse_if_overdue(db: AsyncSession, business_id: uuid.UUID, message: str) -> None:
    if await db.scalar(
        select(Invoice.id).where(
            Invoice.business_id == business_id,
            Invoice.status == InvoiceStatus.open,
            Invoice.due_on < local_today(),
        )
    ):
        raise RuleError(message)

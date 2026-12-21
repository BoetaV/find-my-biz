import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi import status as http

from app.api.deps import Admin, OwnBusiness, Owner, require_role
from app.core.db import Db
from app.models import CampaignStatus, Role
from app.schemas.promotion import (
    AdminReportOut,
    AnswerIn,
    CalendarItem,
    CampaignEdit,
    CampaignIn,
    CampaignOut,
    CampaignPage,
    FiguresIn,
    OwnerCampaignOut,
    ReportIn,
    ReportOut,
    ReportRow,
)
from app.services import campaigns, reports

owner_router = APIRouter(prefix="/owner", tags=["owner"])
admin_router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_role(Role.admin))]
)

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


# --- Owner ---


@owner_router.get("/campaigns", operation_id="listOwnCampaigns")
async def list_own_campaigns(business: OwnBusiness, db: Db) -> list[OwnerCampaignOut]:
    return await campaigns.list_for_owner(db, business)


@owner_router.post("/campaigns/{campaign_id}/answer", operation_id="answerCampaign")
async def answer_campaign(
    campaign_id: uuid.UUID, data: AnswerIn, owner: Owner, business: OwnBusiness, db: Db
) -> OwnerCampaignOut:
    return await campaigns.answer(db, owner, business, campaign_id, data)


@owner_router.get("/reports", operation_id="listOwnReports")
async def list_own_reports(business: OwnBusiness, db: Db) -> list[date]:
    return await reports.published_months(db, business)


@owner_router.get("/reports/{month}", operation_id="getOwnReport")
async def get_own_report(month: date, business: OwnBusiness, db: Db) -> ReportOut:
    return await reports.for_owner(db, business, month)


# --- Admin ---


@admin_router.get("/campaigns", operation_id="listCampaigns")
async def list_campaigns(
    db: Db,
    status: CampaignStatus | None = None,
    business_id: uuid.UUID | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> CampaignPage:
    return await campaigns.list_campaigns(db, status, business_id, limit, offset)


@admin_router.post("/campaigns", status_code=http.HTTP_201_CREATED, operation_id="createCampaign")
async def create_campaign(data: CampaignIn, admin: Admin, db: Db) -> CampaignOut:
    return await campaigns.create(db, admin, data)


@admin_router.get("/campaigns/{campaign_id}", operation_id="getCampaign")
async def get_campaign(campaign_id: uuid.UUID, db: Db) -> CampaignOut:
    return await campaigns.get(db, campaign_id)


@admin_router.put("/campaigns/{campaign_id}", operation_id="editCampaign")
async def edit_campaign(
    campaign_id: uuid.UUID, data: CampaignEdit, admin: Admin, db: Db
) -> CampaignOut:
    return await campaigns.edit(db, admin, campaign_id, data)


@admin_router.post("/campaigns/{campaign_id}/send", operation_id="sendCampaign")
async def send_campaign(campaign_id: uuid.UUID, admin: Admin, db: Db) -> CampaignOut:
    return await campaigns.send(db, admin, campaign_id)


@admin_router.post("/campaigns/{campaign_id}/stop", operation_id="stopCampaign")
async def stop_campaign(campaign_id: uuid.UUID, admin: Admin, db: Db) -> CampaignOut:
    return await campaigns.stop(db, admin, campaign_id)


@admin_router.put("/campaigns/{campaign_id}/figures", operation_id="saveCampaignFigures")
async def save_campaign_figures(
    campaign_id: uuid.UUID, data: FiguresIn, admin: Admin, db: Db
) -> CampaignOut:
    return await campaigns.save_figures(db, admin, campaign_id, data)


@admin_router.get("/calendar", operation_id="getCalendar")
async def get_calendar(db: Db, month: date | None = None) -> list[CalendarItem]:
    return await campaigns.calendar(db, month)


@admin_router.get("/reports", operation_id="listReports")
async def list_reports(db: Db, month: date | None = None) -> list[ReportRow]:
    return await reports.list_for_month(db, month)


@admin_router.get("/reports/{business_id}/{month}", operation_id="getReport")
async def get_report(business_id: uuid.UUID, month: date, db: Db) -> AdminReportOut:
    return await reports.for_admin(db, business_id, month)


@admin_router.put("/reports/{business_id}/{month}", operation_id="saveReport")
async def save_report(
    business_id: uuid.UUID, month: date, data: ReportIn, admin: Admin, db: Db
) -> AdminReportOut:
    return await reports.save(db, admin, business_id, month, data)

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status

from app.api.deps import Admin, OwnBusiness, Owner, client_ip, require_role
from app.core.config import get_settings
from app.core.db import Db
from app.models import ProspectStage, Role
from app.schemas.marketing import (
    CampaignIn,
    CampaignOut,
    CampaignPage,
    ClickIn,
    ClickOut,
    LeadIn,
    LeadOut,
    LeadPage,
    LeadStatusIn,
    ResultsOut,
    SearchIn,
    SpendIn,
)
from app.schemas.prospect import OverviewOut, ProspectIn, ProspectOut, ProspectPage
from app.services import auth, leads, prospects, rate_limit, tracking

router = APIRouter(tags=["tracking"])
owner_router = APIRouter(prefix="/owner", tags=["owner"])
admin_router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_role(Role.admin))]
)

UserAgent = Annotated[str | None, Header()]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


# --- Public ---


async def _countable(request: Request, db: Db, user_agent: str | None) -> bool:
    if tracking.is_robot(user_agent):
        return False
    try:
        limit = get_settings().clicks_per_ip
        await rate_limit.hit(db, "click-ip", client_ip(request), limit)
    except rate_limit.RateLimitedError:
        return False  # Stop counting, but never keep a customer from the business.
    return True


@router.post("/businesses/{slug}/clicks", operation_id="recordClick")
async def record_click(
    slug: str,
    data: ClickIn,
    request: Request,
    response: Response,
    db: Db,
    user_agent: UserAgent = None,
) -> ClickOut:
    settings = get_settings()
    business = await tracking.public_business(db, slug)
    cookie = tracking.cookie_name(business)
    from_link = await tracking.find_campaign(db, business, data.code)
    campaign = from_link or await tracking.find_campaign(db, business, request.cookies.get(cookie))
    out = ClickOut(
        name=business.name,
        whatsapp_phone=business.whatsapp_phone,
        campaign_code=campaign.code if campaign else None,
    )
    if from_link:
        # Holds only the ad's code: nothing that identifies the visitor.
        response.set_cookie(
            cookie,
            from_link.code,
            max_age=tracking.ATTRIBUTION_DAYS * 86400,
            httponly=True,
            secure=settings.is_production,
            samesite="lax",
            path="/",
        )
    token = request.cookies.get(settings.cookie_name)
    user = await auth.user_for_token(db, token) if token else None
    if not tracking.is_insider(user, business) and await _countable(request, db, user_agent):
        await tracking.record_click(db, business, data.type, campaign)
    return out


@router.post("/searches", status_code=status.HTTP_204_NO_CONTENT, operation_id="recordSearch")
async def record_search(
    data: SearchIn, request: Request, db: Db, user_agent: UserAgent = None
) -> None:
    if await _countable(request, db, user_agent):
        await tracking.record_missed_search(db, data.trade, data.place)


# --- Owner ---


@owner_router.get("/leads", operation_id="listLeads")
async def list_leads(
    business: OwnBusiness, db: Db, view: leads.View = "open", limit: Limit = 25, offset: Offset = 0
) -> LeadPage:
    return await leads.list_for_owner(db, business, view, limit, offset)


@owner_router.post("/leads", status_code=status.HTTP_201_CREATED, operation_id="addLead")
async def add_lead(data: LeadIn, owner: Owner, business: OwnBusiness, db: Db) -> LeadOut:
    return await leads.add_by_owner(db, owner, business, data)


@owner_router.post("/leads/{lead_id}/status", operation_id="changeLeadStatus")
async def change_lead_status(
    lead_id: uuid.UUID, data: LeadStatusIn, owner: Owner, business: OwnBusiness, db: Db
) -> LeadOut:
    return await leads.change_by_owner(db, owner, business, lead_id, data)


@owner_router.delete(
    "/leads/{lead_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="removeLead"
)
async def remove_lead(lead_id: uuid.UUID, owner: Owner, business: OwnBusiness, db: Db) -> None:
    await leads.remove(db, owner, business, lead_id)


@owner_router.get("/results", operation_id="getResults")
async def get_results(business: OwnBusiness, db: Db, month: date | None = None) -> ResultsOut:
    return await leads.results(db, business, month)


# --- Admin ---


@admin_router.get("/campaigns", operation_id="listCampaigns")
async def list_campaigns(db: Db, limit: Limit = 50, offset: Offset = 0) -> CampaignPage:
    return await tracking.list_campaigns(db, limit, offset)


@admin_router.post("/campaigns", status_code=status.HTTP_201_CREATED, operation_id="createCampaign")
async def create_campaign(data: CampaignIn, admin: Admin, db: Db) -> CampaignOut:
    return await tracking.create_campaign(db, admin, data)


@admin_router.post("/campaigns/{campaign_id}/spend", operation_id="recordCampaignSpend")
async def record_campaign_spend(
    campaign_id: uuid.UUID, data: SpendIn, admin: Admin, db: Db
) -> CampaignOut:
    return await tracking.record_spend(db, admin, campaign_id, data.spend_cents)


@admin_router.get("/overview", operation_id="getOverview")
async def get_overview(db: Db) -> OverviewOut:
    return await prospects.overview(db)


@admin_router.get("/prospects", operation_id="listProspects")
async def list_prospects(
    db: Db,
    stage: ProspectStage | None = None,
    due: bool = False,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ProspectPage:
    return await prospects.list_prospects(db, stage, due, limit, offset)


@admin_router.post("/prospects", status_code=status.HTTP_201_CREATED, operation_id="addProspect")
async def add_prospect(data: ProspectIn, admin: Admin, db: Db) -> ProspectOut:
    return await prospects.save(db, admin, data)


@admin_router.put("/prospects/{prospect_id}", operation_id="saveProspect")
async def save_prospect(
    prospect_id: uuid.UUID, data: ProspectIn, admin: Admin, db: Db
) -> ProspectOut:
    return await prospects.save(db, admin, data, prospect_id)


@admin_router.delete(
    "/prospects/{prospect_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="removeProspect",
)
async def remove_prospect(prospect_id: uuid.UUID, admin: Admin, db: Db) -> None:
    await prospects.remove(db, admin, prospect_id)

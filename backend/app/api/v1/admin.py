import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import Admin, require_role
from app.core.db import Db
from app.models import BusinessStatus, Role
from app.schemas.business import (
    AdminBusinessOut,
    BusinessListItem,
    BusinessPage,
    RegistrationCheckIn,
    SecondTradeIn,
    StatusIn,
    TradeServiceIn,
)
from app.schemas.catalog import TradeServiceOut
from app.services import businesses, catalog

router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_role(Role.admin))]
)


@router.get("/businesses", operation_id="listBusinesses")
async def list_businesses(
    db: Db,
    status: BusinessStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> BusinessPage:
    total, rows = await businesses.list_for_admin(db, status, limit, offset)
    return BusinessPage(total=total, items=[BusinessListItem.model_validate(b) for b in rows])


@router.get("/businesses/{business_id}", operation_id="getBusinessForReview")
async def get_business(business_id: uuid.UUID, db: Db) -> AdminBusinessOut:
    return businesses.admin_out(await businesses.get_for_admin(db, business_id))


@router.post("/businesses/{business_id}/status", operation_id="changeBusinessStatus")
async def change_status(
    business_id: uuid.UUID, data: StatusIn, admin: Admin, db: Db
) -> AdminBusinessOut:
    business = await businesses.change_status(db, admin, business_id, data.status, data.note)
    return businesses.admin_out(business)


@router.post("/businesses/{business_id}/second-trade", operation_id="decideSecondTrade")
async def decide_second_trade(
    business_id: uuid.UUID, data: SecondTradeIn, admin: Admin, db: Db
) -> AdminBusinessOut:
    business = await businesses.decide_second_trade(db, admin, business_id, approved=data.approved)
    return businesses.admin_out(business)


@router.post("/trade-services", operation_id="addTradeService")
async def add_trade_service(data: TradeServiceIn, admin: Admin, db: Db) -> TradeServiceOut:
    return TradeServiceOut.model_validate(await catalog.add_service(db, admin, data))


@router.post("/registrations/{registration_id}/check", operation_id="checkRegistration")
async def check_registration(
    registration_id: uuid.UUID, data: RegistrationCheckIn, admin: Admin, db: Db
) -> AdminBusinessOut:
    business = await businesses.check_registration(
        db, admin, registration_id, verified=data.verified, expires_on=data.expires_on
    )
    return businesses.admin_out(business)

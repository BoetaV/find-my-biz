from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import OwnBusiness, require_role
from app.core.db import Db
from app.models import Role
from app.schemas.catalog import BusinessOut
from app.services import catalog

owner_router = APIRouter(prefix="/owner", tags=["owner"])
admin_router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_role(Role.admin))]
)


@owner_router.get("/business", operation_id="getOwnBusiness")
async def get_own_business(business: OwnBusiness) -> BusinessOut:
    return BusinessOut.model_validate(business)


@admin_router.get("/businesses", operation_id="listBusinesses")
async def list_businesses(
    db: Db,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[BusinessOut]:
    rows = await catalog.list_businesses(db, limit, offset)
    return [BusinessOut.model_validate(b) for b in rows]

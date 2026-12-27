from typing import Annotated

from fastapi import APIRouter, Query

from app.core.db import Db
from app.schemas.catalog import PlaceOut, TradeCategoryOut
from app.services import catalog

router = APIRouter(tags=["catalog"])


@router.get("/trades", operation_id="listTrades")
async def list_trades(db: Db) -> list[TradeCategoryOut]:
    return [TradeCategoryOut.model_validate(c) for c in await catalog.list_trades(db)]


@router.get("/places", operation_id="searchPlaces")
async def search_places(
    db: Db,
    q: Annotated[str, Query(min_length=2, max_length=80)],
    limit: Annotated[int, Query(ge=1, le=20)] = 8,
    province: Annotated[str | None, Query(max_length=120)] = None,
) -> list[PlaceOut]:
    """Towns and suburbs, in one province if it is given."""
    return await catalog.search_places(db, q, limit, province)


@router.get("/places/all", operation_id="listPlaces")
async def list_places(db: Db) -> list[PlaceOut]:
    """Every place: towns, suburbs, metros, districts and provinces."""
    return await catalog.list_places(db)

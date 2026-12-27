import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response
from fastapi.responses import FileResponse

from app.core.db import Db
from app.integrations.storage import get_storage
from app.schemas.business import PlaceTradesOut, PublicBusinessOut, SearchOut, SitemapOut
from app.services import directory, share_image
from app.services.businesses import NotFoundError

router = APIRouter(tags=["directory"])


@router.get("/search", operation_id="search")
async def search(
    db: Db,
    trade: Annotated[str, Query(max_length=80)],
    place: Annotated[str, Query(max_length=120)],
    service: Annotated[str | None, Query(max_length=80)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SearchOut:
    return await directory.search(db, trade, place, service, limit, offset)


@router.get("/places/{slug}/trades", operation_id="tradesInPlace")
async def trades_in_place(slug: str, db: Db) -> PlaceTradesOut:
    """The trades a customer can find in this town or suburb, with how many businesses each."""
    return await directory.trades_in(db, slug)


@router.get("/businesses/{slug}", operation_id="getBusiness")
async def get_business(slug: str, db: Db) -> PublicBusinessOut:
    return await directory.get_public(db, slug)


@router.get("/businesses/{slug}/share-image", operation_id="getShareImage", response_class=Response)
async def get_share_image(slug: str, db: Db) -> Response:
    return Response(
        await share_image.make(db, slug),
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@router.get("/sitemap", operation_id="getSitemap")
async def get_sitemap(db: Db) -> SitemapOut:
    return await directory.sitemap(db)


@router.get("/photos/{photo_id}", operation_id="getPhoto", response_class=FileResponse)
def get_photo(photo_id: uuid.UUID) -> FileResponse:
    path = get_storage().path(photo_id)
    if path is None:
        raise NotFoundError
    # A photo never changes: a new upload gets a new id.
    return FileResponse(
        path,
        media_type="image/webp",
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )

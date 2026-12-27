import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, status

from app.api.deps import OwnBusiness, Owner
from app.core.config import get_settings
from app.core.db import Db
from app.models import PhotoKind
from app.schemas.business import OwnBusinessOut, PhotoOut, ProfileIn
from app.services import businesses, photos

router = APIRouter(prefix="/owner", tags=["owner"])
PicturePlace = Literal["logo", "flyer"]


@router.get("/business", operation_id="getOwnBusiness")
async def get_own_business(business: OwnBusiness) -> OwnBusinessOut:
    return businesses.own_out(business)


@router.put("/business", operation_id="saveOwnBusiness")
async def save_own_business(data: ProfileIn, owner: Owner, db: Db) -> OwnBusinessOut:
    return businesses.own_out(await businesses.save_profile(db, owner, data))


@router.post("/business/submit", operation_id="submitOwnBusiness")
async def submit_own_business(owner: Owner, db: Db) -> OwnBusinessOut:
    return businesses.own_out(await businesses.submit(db, owner))


_IMAGE_BODY = {
    "requestBody": {
        "required": True,
        "content": {"image/*": {"schema": {"type": "string", "format": "binary"}}},
    }
}


async def _image(request: Request) -> bytes:
    """The request body is the image file itself."""
    limit = get_settings().max_photo_bytes
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > limit:
            raise HTTPException(
                status.HTTP_413_CONTENT_TOO_LARGE, "That photo is too large. Try a smaller one"
            )
    return bytes(data)


@router.post(
    "/photos",
    status_code=status.HTTP_201_CREATED,
    operation_id="addPhoto",
    openapi_extra=_IMAGE_BODY,
)
async def add_photo(request: Request, owner: Owner, db: Db) -> PhotoOut:
    return PhotoOut.model_validate(await photos.add(db, owner, await _image(request)))


@router.put("/pictures/{place}", operation_id="setPicture", openapi_extra=_IMAGE_BODY)
async def set_picture(place: PicturePlace, request: Request, owner: Owner, db: Db) -> PhotoOut:
    """The logo or the price list. A new one takes the place of the old one."""
    kind = PhotoKind(place)
    return PhotoOut.model_validate(await photos.set_picture(db, owner, kind, await _image(request)))


@router.delete(
    "/pictures/{place}", status_code=status.HTTP_204_NO_CONTENT, operation_id="removePicture"
)
async def remove_picture(place: PicturePlace, owner: Owner, db: Db) -> None:
    await photos.set_picture(db, owner, PhotoKind(place), None)


@router.put(
    "/services/{service_id}/picture",
    operation_id="setServicePicture",
    openapi_extra=_IMAGE_BODY,
)
async def set_service_picture(
    service_id: uuid.UUID, request: Request, owner: Owner, db: Db
) -> PhotoOut:
    data = await _image(request)
    return PhotoOut.model_validate(
        await photos.set_picture(db, owner, PhotoKind.service, data, service_id)
    )


@router.delete(
    "/services/{service_id}/picture",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="removeServicePicture",
)
async def remove_service_picture(service_id: uuid.UUID, owner: Owner, db: Db) -> None:
    await photos.set_picture(db, owner, PhotoKind.service, None, service_id)


@router.delete(
    "/photos/{photo_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="removePhoto"
)
async def remove_photo(photo_id: uuid.UUID, owner: Owner, db: Db) -> None:
    await photos.remove(db, owner, photo_id)

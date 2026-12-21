"""Where Meta tells us what happened to a message, and who wants us to stop."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from fastapi.responses import PlainTextResponse

from app.core.db import Db
from app.integrations.whatsapp import is_from_meta, is_right_verify_token
from app.services import whatsapp

router = APIRouter(prefix="/whatsapp", include_in_schema=False)
MAX_BYTES = 3_000_000  # Meta's own maximum


@router.get("/webhook")
async def confirm_address(
    mode: Annotated[str, Query(alias="hub.mode")],
    token: Annotated[str, Query(alias="hub.verify_token")],
    challenge: Annotated[str, Query(alias="hub.challenge", max_length=200)],
) -> PlainTextResponse:
    """Meta asks once whether this address is ours."""
    if mode != "subscribe" or not is_right_verify_token(token):
        raise HTTPException(status.HTTP_403_FORBIDDEN)
    return PlainTextResponse(challenge)


@router.post("/webhook")
async def take_news(request: Request, db: Db) -> Response:
    body = b""
    async for part in request.stream():
        body += part
        if len(body) > MAX_BYTES:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE)
    if not is_from_meta(body, request.headers.get("x-hub-signature-256", "")):
        raise HTTPException(status.HTTP_403_FORBIDDEN)
    await whatsapp.take_news(db, body)
    return Response(status_code=status.HTTP_200_OK)

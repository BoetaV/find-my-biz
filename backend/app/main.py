from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.v1 import (
    admin,
    auth,
    billing,
    bookings,
    catalog,
    directory,
    owner,
    promotion,
    reviews,
    tracking,
    whatsapp,
)
from app.core.config import get_settings
from app.core.db import Db
from app.services.businesses import NotFoundError, RuleError
from app.services.rate_limit import RateLimitedError

_production = get_settings().is_production
app = FastAPI(
    title="Khangela API",
    version="0.1.0",
    docs_url=None if _production else "/docs",
    redoc_url=None,
    openapi_url=None if _production else "/openapi.json",
)


@app.middleware("http")
async def check_origin(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """CSRF: a browser always sends Origin on cross-site writes, so refuse unknown ones."""
    origin = request.headers.get("origin")
    if (
        request.method not in ("GET", "HEAD", "OPTIONS")
        and origin is not None
        and origin not in get_settings().allowed_origins
    ):
        return JSONResponse({"detail": "Request blocked"}, status_code=403)
    return await call_next(request)


@app.exception_handler(RateLimitedError)
async def rate_limited(_: Request, exc: RateLimitedError) -> JSONResponse:
    return JSONResponse(
        {"detail": "Too many attempts. Please wait a few minutes and try again."},
        status_code=429,
        headers={"Retry-After": str(exc.retry_after)},
    )


@app.exception_handler(NotFoundError)
async def not_found(_: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse({"detail": "Not found"}, status_code=404)


@app.exception_handler(RuleError)
async def rule_broken(_: Request, exc: RuleError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(RequestValidationError)
async def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
    """Drop the submitted values: the default response echoes passwords back."""
    errors = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
    return JSONResponse({"detail": errors}, status_code=422)


for router in (
    auth.router,
    catalog.router,
    directory.router,
    bookings.router,
    owner.router,
    bookings.owner_router,
    admin.router,
    tracking.router,
    tracking.owner_router,
    tracking.admin_router,
    promotion.owner_router,
    promotion.admin_router,
    billing.router,
    billing.owner_router,
    billing.admin_router,
    reviews.router,
    reviews.owner_router,
    reviews.admin_router,
    whatsapp.router,
):
    app.include_router(router, prefix="/api/v1")


@app.get("/api/v1/health", tags=["system"], operation_id="health")
async def health(db: Db) -> dict[str, str]:
    await db.execute(text("SELECT 1"))
    return {"status": "ok"}

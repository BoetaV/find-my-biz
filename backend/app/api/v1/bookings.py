import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Request, status

from app.api.deps import OwnBusiness, Owner, client_ip
from app.core.config import get_settings
from app.core.db import Db
from app.schemas.booking import (
    BookedOut,
    BookingIn,
    BookingPage,
    BookingStatusIn,
    BookingSummary,
    CustomerBookingOut,
    DaySlots,
    OwnerBookingOut,
    TimeOffIn,
    TimeOffOut,
    TokenIn,
)
from app.services import bookings, rate_limit

router = APIRouter(tags=["bookings"])
owner_router = APIRouter(prefix="/owner", tags=["owner"])


@router.get("/businesses/{slug}/slots", operation_id="listFreeTimes")
async def list_free_times(
    slug: str,
    db: Db,
    service_id: uuid.UUID | None = None,
    first: Annotated[date | None, Query(alias="from")] = None,
    days: Annotated[int, Query(ge=1, le=31)] = 14,
) -> list[DaySlots]:
    return await bookings.free_days(db, slug, service_id, first, days)


@router.post(
    "/businesses/{slug}/bookings",
    status_code=status.HTTP_201_CREATED,
    operation_id="requestBooking",
)
async def request_booking(slug: str, data: BookingIn, request: Request, db: Db) -> BookedOut:
    settings = get_settings()
    await rate_limit.hit(db, "booking-ip", client_ip(request), settings.booking_attempts_per_ip)
    await rate_limit.hit(db, "booking-phone", data.phone, settings.booking_attempts_per_phone)
    return BookedOut.model_validate(await bookings.request_booking(db, slug, data, request.cookies))


# The private token travels in the body, because addresses end up in access logs.
@router.post("/bookings/lookup", operation_id="lookUpBooking")
async def look_up_booking(data: TokenIn, db: Db) -> CustomerBookingOut:
    return await bookings.for_customer(db, data.token)


@router.post("/bookings/cancel", operation_id="cancelBooking")
async def cancel_booking(data: TokenIn, db: Db) -> CustomerBookingOut:
    return await bookings.cancel_by_customer(db, data.token)


@router.post("/bookings/whatsapp/stop", operation_id="stopWhatsapp")
async def stop_whatsapp(data: TokenIn, db: Db) -> CustomerBookingOut:
    return await bookings.stop_whatsapp(db, data.token)


@owner_router.get("/bookings", operation_id="listOwnBookings")
async def list_own_bookings(
    business: OwnBusiness,
    db: Db,
    view: bookings.View = "requests",
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> BookingPage:
    return await bookings.list_for_owner(db, business, view, limit, offset)


@owner_router.get("/bookings/summary", operation_id="getBookingSummary")
async def get_booking_summary(business: OwnBusiness, db: Db) -> BookingSummary:
    return await bookings.summary(db, business)


@owner_router.post("/bookings/{booking_id}/status", operation_id="changeBookingStatus")
async def change_booking_status(
    booking_id: uuid.UUID, data: BookingStatusIn, owner: Owner, business: OwnBusiness, db: Db
) -> OwnerBookingOut:
    return await bookings.change_by_owner(db, owner, business, booking_id, data.status, data.note)


@owner_router.get("/time-off", operation_id="listTimeOff")
async def list_time_off(business: OwnBusiness, db: Db) -> list[TimeOffOut]:
    return await bookings.list_time_off(db, business)


@owner_router.post("/time-off", status_code=status.HTTP_201_CREATED, operation_id="addTimeOff")
async def add_time_off(data: TimeOffIn, business: OwnBusiness, db: Db) -> TimeOffOut:
    return await bookings.add_time_off(db, business, data)


@owner_router.delete(
    "/time-off/{time_off_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="removeTimeOff",
)
async def remove_time_off(time_off_id: uuid.UUID, business: OwnBusiness, db: Db) -> None:
    await bookings.remove_time_off(db, business, time_off_id)

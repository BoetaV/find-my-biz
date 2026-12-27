import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import LOCAL, local_today
from app.models import AuditLog, Booking, Job
from tests.conftest import as_input, live_business, profile, register_owner

EVERY_DAY = [{"weekday": d, "opens": "08:00", "closes": "12:00"} for d in range(7)]


async def bookable(client: AsyncClient, **service: Any) -> dict[str, Any]:
    job = {"name": "Fix a leak", "price_type": "from", "price_cents": 45050, **service}
    return await live_business(client, hours=EVERY_DAY, services=[job])


def at(hour: int, minute: int = 0, days: int = 2) -> str:
    day = local_today() + timedelta(days=days)
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=LOCAL).isoformat()


async def book(client: AsyncClient, business: dict[str, Any], start: str, **changes: Any) -> Any:
    body = {
        "service_id": business["services"][0]["id"],
        "starts_at": start,
        "name": "Sipho Customer",
        "phone": f"082{uuid.uuid4().int % 10**7:07d}",
        "suburb": "Walmer",
        **changes,
    }
    return await client.post(f"/businesses/{business['slug']}/bookings", json=body)


async def free(client: AsyncClient, business: dict[str, Any], days: int = 2) -> list[str]:
    params = {
        "service_id": business["services"][0]["id"],
        "from": str(local_today() + timedelta(days=days)),
        "days": "1",
    }
    response = await client.get(f"/businesses/{business['slug']}/slots", params=params)
    [day] = response.json()
    return [f"{datetime.fromisoformat(s).astimezone(LOCAL):%H:%M}" for s in day["starts"]]


async def first_id(client: AsyncClient, view: str = "requests") -> str:
    items = (await client.get("/owner/bookings", params={"view": view})).json()["items"]
    return str(items[0]["id"])


async def change(client: AsyncClient, booking_id: str, status: str, note: str = "") -> int:
    body = {"status": status, "note": note}
    return (await client.post(f"/owner/bookings/{booking_id}/status", json=body)).status_code


async def move_to_past(db: AsyncSession, business_id: str) -> None:
    await db.execute(
        text(
            "UPDATE bookings SET during = tstzrange(now() - interval '3 hours',"
            " now() - interval '2 hours') WHERE business_id = :id"
        ),
        {"id": business_id},
    )
    await db.commit()


# --- Double booking ---


async def test_database_refuses_overlap(client: AsyncClient, db: AsyncSession) -> None:
    business = await bookable(client)
    start = datetime(2031, 1, 6, 8, tzinfo=UTC)

    def row(begin: datetime, status: str) -> Booking:
        return Booking(
            business_id=uuid.UUID(business["id"]),
            service_name="x",
            price_type="quote",
            customer_name="x",
            customer_phone="+27821234567",
            suburb="x",
            source="test",
            status=status,
            during=Range(begin, begin + timedelta(hours=1)),
        )

    db.add_all([row(start, "confirmed"), row(start, "cancelled"), row(start, "declined")])
    db.add(row(start + timedelta(hours=1), "requested"))  # touching is not overlapping
    await db.commit()
    db.add(row(start + timedelta(minutes=30), "requested"))
    with pytest.raises(IntegrityError, match="ex_bookings_no_overlap"):
        await db.commit()
    await db.rollback()


async def test_only_one_of_many_simultaneous_requests_wins(client: AsyncClient) -> None:
    business = await bookable(client)
    results = await asyncio.gather(*(book(client, business, at(9)) for _ in range(4)))
    assert sorted(r.status_code for r in results) == [201, 409, 409, 409]
    assert "no longer free" in next(r for r in results if r.status_code == 409).text


async def test_same_time_at_another_business_is_fine(client: AsyncClient) -> None:
    first, second = await bookable(client), await bookable(client)
    assert (await book(client, first, at(9))).status_code == 201
    assert (await book(client, second, at(9))).status_code == 201


# --- Several bookings at once ---


async def with_chairs(client: AsyncClient, chairs: int) -> dict[str, Any]:
    cut = {"name": "Haircut", "price_type": "fixed", "price_cents": 12000}
    return await live_business(client, hours=EVERY_DAY, services=[cut], bookings_at_once=chairs)


async def test_simultaneous_requests_fill_every_chair_and_no_more(client: AsyncClient) -> None:
    shop = await with_chairs(client, 3)
    results = await asyncio.gather(*(book(client, shop, at(9)) for _ in range(6)))
    assert sorted(r.status_code for r in results) == [201, 201, 201, 409, 409, 409]
    assert "09:00" not in await free(client, shop)
    assert "10:00" in await free(client, shop)


async def test_room_split_over_two_chairs_is_still_used(
    client: AsyncClient, db: AsyncSession
) -> None:
    shop = await with_chairs(client, 2)
    await book(client, shop, at(10))
    await book(client, shop, at(10))
    # The first of the two goes away, so 10:00 is left in the second lane.
    first = await db.scalar(
        select(Booking.id).where(Booking.business_id == uuid.UUID(shop["id"]), Booking.lane == 1)
    )
    assert await change(client, str(first), "declined") == 200
    await book(client, shop, at(9))
    # 09:30 now touches a booking in each lane, but only one is busy at any moment.
    assert "09:30" in await free(client, shop)
    assert (await book(client, shop, at(9, 30))).status_code == 201
    assert "09:30" not in await free(client, shop)
    assert (await book(client, shop, at(9, 30))).status_code == 409
    lanes = await db.execute(
        select(Booking.during, Booking.lane).where(
            Booking.business_id == uuid.UUID(shop["id"]), Booking.status == "requested"
        )
    )
    starts = [(r.lower, n) for r, n in lanes if r.lower]
    assert sorted((f"{s.astimezone(LOCAL):%H:%M}", n) for s, n in starts) == [
        ("09:00", 1),
        ("09:30", 2),
        ("10:00", 1),
    ]


async def test_fewer_chairs_keeps_bookings_and_stops_new_ones(client: AsyncClient) -> None:
    shop = await with_chairs(client, 2)
    await book(client, shop, at(9))
    await book(client, shop, at(9))
    changed = profile(
        name=shop["name"],
        hours=EVERY_DAY,
        services=[as_input(s) for s in shop["services"]],
        bookings_at_once=1,
    )
    assert (await client.put("/owner/business", json=changed)).status_code == 200
    assert (await client.get("/owner/bookings")).json()["total"] == 2
    assert "09:00" not in await free(client, shop)
    assert (await book(client, shop, at(9))).status_code == 409
    assert (await book(client, shop, at(10))).status_code == 201


async def test_time_off_closes_every_chair(client: AsyncClient) -> None:
    shop = await with_chairs(client, 3)
    await client.post("/owner/time-off", json={"starts_at": at(0), "ends_at": at(23)})
    assert await free(client, shop) == []


@pytest.mark.parametrize("chairs", [0, 51, "many"])
async def test_chairs_must_make_sense(client: AsyncClient, chairs: Any) -> None:
    await register_owner(client)
    response = await client.put("/owner/business", json=profile(bookings_at_once=chairs))
    assert response.status_code == 422


# --- Free times ---


async def test_free_times_respect_hours_length_bookings_and_time_off(client: AsyncClient) -> None:
    business = await bookable(client, duration_minutes=90)
    assert await free(client, business) == ["08:00", "08:30", "09:00", "09:30", "10:00", "10:30"]
    assert (await book(client, business, at(8))).status_code == 201
    assert await free(client, business) == ["09:30", "10:00", "10:30"]

    off = await client.post("/owner/time-off", json={"starts_at": at(11), "ends_at": at(23)})
    assert (off.status_code, off.json()["clashes"]) == (201, 0)
    assert await free(client, business) == ["09:30"]
    assert (await client.delete(f"/owner/time-off/{off.json()['id']}")).status_code == 204
    assert await free(client, business) == ["09:30", "10:00", "10:30"]


async def test_time_off_reports_bookings_in_the_way(client: AsyncClient) -> None:
    business = await bookable(client)
    await book(client, business, at(9))
    body = {"starts_at": at(0), "ends_at": at(23)}
    assert (await client.post("/owner/time-off", json=body)).json()["clashes"] == 1


@pytest.mark.parametrize(
    "start", [at(7), at(11, 30), at(9, 10), at(9, days=-1), at(9, days=61), at(9, days=4000)]
)
async def test_times_that_are_not_offered_are_refused(client: AsyncClient, start: str) -> None:
    assert (await book(client, await bookable(client), start)).status_code == 409


async def test_declining_or_cancelling_frees_the_time(client: AsyncClient) -> None:
    business = await bookable(client)
    await book(client, business, at(9))
    assert "09:00" not in await free(client, business)
    assert await change(client, await first_id(client), "declined") == 200
    assert "09:00" in await free(client, business)


# --- Requests from customers ---


async def test_customer_needs_only_name_and_phone(client: AsyncClient) -> None:
    business = await bookable(client)
    booked = await book(client, business, at(9), phone="082 123 4567")
    assert booked.status_code == 201
    token = booked.json()["manage_token"]
    seen = (await client.post("/bookings/lookup", json={"token": token})).json()
    assert (seen["status"], seen["can_cancel"], seen["price_cents"]) == ("requested", True, 45050)
    item = (await client.get("/owner/bookings")).json()["items"][0]
    assert item["customer_phone"] == "+27821234567"
    assert "manage_token" not in item


async def test_price_is_kept_when_the_service_changes(client: AsyncClient) -> None:
    business = await bookable(client)
    token = (await book(client, business, at(9))).json()["manage_token"]
    await client.put(
        "/owner/business",
        json=profile(name=business["name"], services=[{"name": "Other", "price_type": "quote"}]),
    )
    seen = (await client.post("/bookings/lookup", json={"token": token})).json()
    assert (seen["service_name"], seen["price_cents"]) == ("Fix a leak", 45050)


@pytest.mark.parametrize(
    "changes",
    [{"phone": "123"}, {"name": ""}, {"suburb": ""}, {"email": "x"}, {"status": "confirmed"}],
)
async def test_bad_details_are_refused(client: AsyncClient, changes: dict[str, str]) -> None:
    assert (await book(client, await bookable(client), at(9), **changes)).status_code == 422


async def test_time_without_a_zone_is_refused(client: AsyncClient) -> None:
    response = await book(client, await bookable(client), at(9)[:19])
    assert response.status_code == 422


async def test_one_phone_cannot_fill_the_calendar(client: AsyncClient) -> None:
    business = await bookable(client)
    codes = [
        (await book(client, business, at(hour), phone="0821112222")).status_code
        for hour in (8, 9, 10, 11)
    ]
    assert codes == [201, 201, 201, 409]
    more = [await book(client, business, at(11), phone="0821112222") for _ in range(2)]
    assert [r.status_code for r in more] == [409, 429]


async def test_hidden_business_or_foreign_service_cannot_be_booked(client: AsyncClient) -> None:
    live = await bookable(client)
    await register_owner(client)
    draft = (await client.put("/owner/business", json=profile(hours=EVERY_DAY))).json()
    assert (await book(client, draft, at(9))).status_code == 404
    foreign = draft["services"][0]["id"]
    assert (await book(client, live, at(9), service_id=foreign)).status_code == 404


async def test_customer_can_cancel_once(client: AsyncClient) -> None:
    business = await bookable(client)
    token = {"token": (await book(client, business, at(9))).json()["manage_token"]}
    assert await change(client, await first_id(client), "confirmed") == 200
    cancelled = await client.post("/bookings/cancel", json=token)
    assert (cancelled.status_code, cancelled.json()["status"]) == (200, "cancelled")
    assert (await client.post("/bookings/cancel", json=token)).status_code == 409
    wrong = {"token": "x" * 43}
    assert (await client.post("/bookings/cancel", json=wrong)).status_code == 404


async def test_customer_cannot_cancel_after_the_start(
    client: AsyncClient, db: AsyncSession
) -> None:
    business = await bookable(client)
    token = {"token": (await book(client, business, at(9))).json()["manage_token"]}
    await move_to_past(db, business["id"])
    assert (await client.post("/bookings/lookup", json=token)).json()["can_cancel"] is False
    assert (await client.post("/bookings/cancel", json=token)).status_code == 409


# --- Owner ---


async def test_status_flow_is_enforced_and_logged(client: AsyncClient, db: AsyncSession) -> None:
    business = await bookable(client)
    await book(client, business, at(9))
    booking = await first_id(client)
    for wrong in ("completed", "no_show", "cancelled", "requested"):
        assert await change(client, booking, wrong) == 409, wrong
    assert await change(client, booking, "confirmed") == 200
    for wrong in ("confirmed", "declined", "completed", "no_show"):  # it has not started yet
        assert await change(client, booking, wrong) == 409, wrong
    await move_to_past(db, business["id"])
    assert await change(client, await first_id(client, "unfinished"), "completed") == 200
    for wrong in ("confirmed", "cancelled", "no_show"):
        assert await change(client, booking, wrong) == 409, wrong

    logs = await db.scalars(
        select(AuditLog).where(AuditLog.entity_id == booking).order_by(AuditLog.id)
    )
    assert [(r.detail["old"], r.detail["new"], r.detail["by"]) for r in logs] == [
        (None, "requested", "customer"),
        ("requested", "confirmed", "owner"),
        ("confirmed", "completed", "owner"),
    ]


async def test_past_request_cannot_be_confirmed(client: AsyncClient, db: AsyncSession) -> None:
    business = await bookable(client)
    await book(client, business, at(9))
    await move_to_past(db, business["id"])
    booking = await first_id(client)
    assert await change(client, booking, "confirmed") == 409
    assert await change(client, booking, "declined") == 200


async def test_owner_cannot_touch_another_businesss_bookings(client: AsyncClient) -> None:
    first = await bookable(client)
    await book(client, first, at(9))
    booking = await first_id(client)
    away = {"starts_at": at(9, days=5), "ends_at": at(10, days=5)}
    off = (await client.post("/owner/time-off", json=away)).json()["id"]

    await bookable(client)  # now logged in as a different owner
    assert (await client.get("/owner/bookings")).json() == {"total": 0, "items": []}
    assert (await client.get("/owner/bookings/summary")).json()["requests"] == 0
    assert (await client.get("/owner/time-off")).json() == []
    assert await change(client, booking, "confirmed") == 404
    assert (await client.delete(f"/owner/time-off/{off}")).status_code == 404

    client.cookies.clear()
    assert (await client.get("/owner/bookings")).status_code == 401
    assert await change(client, booking, "confirmed") == 401


async def test_summary_counts(client: AsyncClient, db: AsyncSession) -> None:
    business = await bookable(client)
    await book(client, business, at(9))
    await book(client, business, at(10))
    assert await change(client, await first_id(client), "confirmed") == 200
    # Put the confirmed one at a moment that is certainly today.
    noon = datetime.combine(local_today(), datetime.min.time(), LOCAL) + timedelta(hours=12)
    confirmed = await db.scalar(
        select(Booking).where(
            Booking.business_id == uuid.UUID(business["id"]), Booking.status == "confirmed"
        )
    )
    assert confirmed is not None
    confirmed.during = Range(noon, noon + timedelta(hours=1))
    await db.commit()
    result = (await client.get("/owner/bookings/summary")).json()
    assert (result["requests"], len(result["today"])) == (1, 1)


async def test_jobs_hold_no_personal_details(client: AsyncClient, db: AsyncSession) -> None:
    await book(client, await bookable(client), at(9), email="sipho@example.com")
    columns = set(Job.__table__.columns.keys())
    assert not {"email", "phone", "payload"} & columns
    assert await db.scalar(select(Job.kind).where(Job.kind == "owner_new_request").limit(1))

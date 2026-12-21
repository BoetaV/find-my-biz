from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.jobs.worker import _email_for
from app.models import AuditLog, Booking, Job, Review
from app.services import reviews
from tests.conftest import live_business
from tests.test_bookings import EVERY_DAY, at, book, bookable, change, first_id, move_to_past
from tests.test_promotion import as_admin

type Json = dict[str, Any]


async def finished(
    client: AsyncClient, db: AsyncSession, business: Json, hour: int = 9, **customer: Any
) -> str:
    """A completed booking. Returns the customer's private token."""
    booked = await book(client, business, at(hour), **customer)
    assert booked.status_code == 201, booked.text
    assert await change(client, await first_id(client), "confirmed") == 200
    await move_to_past(db, business["id"])
    assert await change(client, await first_id(client, "unfinished"), "completed") == 200
    return str(booked.json()["manage_token"])


async def write(client: AsyncClient, token: str, rating: int = 5, words: str = "Neat work") -> Any:
    body = {"token": token, "rating": rating, "text": words}
    return await client.post("/bookings/review", json=body)


async def own(client: AsyncClient) -> Json:
    page: Json = (await client.get("/owner/reviews")).json()
    return page


async def page_of(client: AsyncClient, business: Json) -> Json:
    page: Json = (await client.get(f"/businesses/{business['slug']}")).json()
    return page


async def test_only_a_completed_booking_can_be_reviewed(
    client: AsyncClient, db: AsyncSession
) -> None:
    business = await bookable(client)
    token = (await book(client, business, at(9))).json()["manage_token"]
    assert (await write(client, token)).status_code == 409
    booking_id = await first_id(client)
    assert await change(client, booking_id, "confirmed") == 200
    assert (await write(client, token)).status_code == 409
    seen = (await client.post("/bookings/lookup", json={"token": token})).json()
    assert not seen["can_review"]
    await move_to_past(db, business["id"])
    assert await change(client, booking_id, "completed") == 200

    saved = await write(client, token, 4, "  Fixed it.  ")
    assert saved.status_code == 200
    assert saved.json()["review"] == {
        "rating": 4,
        "text": "Fixed it.",
        "reply": None,
        "hidden_for": None,
    }
    assert (await write(client, "x" * 43)).status_code == 404


async def test_missed_booking_cannot_be_reviewed(client: AsyncClient, db: AsyncSession) -> None:
    business = await bookable(client)
    token = (await book(client, business, at(9))).json()["manage_token"]
    booking_id = await first_id(client)
    await change(client, booking_id, "confirmed")
    await move_to_past(db, business["id"])
    assert await change(client, booking_id, "no_show") == 200
    assert (await write(client, token)).status_code == 409


async def test_reviews_close_after_90_days(client: AsyncClient, db: AsyncSession) -> None:
    business = await bookable(client)
    token = await finished(client, db, business)
    await db.execute(
        text(
            "UPDATE bookings SET during = tstzrange(now() - interval '92 days',"
            " now() - interval '91 days') WHERE business_id = :id"
        ),
        {"id": business["id"]},
    )
    await db.commit()
    assert (await write(client, token)).status_code == 409


@pytest.mark.parametrize("phone", ["082 123 4567", "+27821234567"])
async def test_owner_cannot_review_themselves(
    client: AsyncClient, db: AsyncSession, phone: str
) -> None:
    business = await bookable(client)  # The owner registers with this number.
    token = await finished(client, db, business, phone=phone)
    assert (await write(client, token)).status_code == 409
    assert (await page_of(client, business))["rating"] is None


async def test_public_page_shows_first_name_average_and_count(
    client: AsyncClient, db: AsyncSession
) -> None:
    details = {
        "areas": ["bhisho"],
        "hours": EVERY_DAY,
        "services": [{"name": "Fix a leak", "price_type": "quote"}],
    }
    quiet = await live_business(client, **details)
    business = await live_business(client, **details)
    empty = await page_of(client, business)
    assert (empty["rating"], empty["reviews"]) == (None, [])
    for hour, rating in ((8, 5), (9, 4), (10, 4)):
        token = await finished(client, db, business, hour)
        assert (await write(client, token, rating)).status_code == 200
    page = await page_of(client, business)
    assert page["rating"] == {"average": 4.3, "count": 3}
    assert {r["name"] for r in page["reviews"]} == {"Sipho"}
    assert "Customer" not in str(page["reviews"])
    search: dict[str, str | int] = {"trade": "plumbers", "place": "bhisho", "limit": 50}
    found = (await client.get("/search", params=search)).json()["businesses"]
    cards = {b["slug"]: b["rating"] for b in found}
    assert cards[business["slug"]] == {"average": 4.3, "count": 3}
    assert cards[quiet["slug"]] is None


async def test_one_review_per_booking_that_can_change_and_go(
    client: AsyncClient, db: AsyncSession
) -> None:
    business = await bookable(client)
    token = await finished(client, db, business)
    await write(client, token, 1, "Late")
    [first] = (await own(client))["items"]
    answer = {"written_at": first["written_at"], "reply": "Sorry, the road was closed"}
    path = f"/owner/reviews/{first['id']}"
    assert (await client.post(f"{path}/reply", json=answer)).status_code == 200
    assert (await page_of(client, business))["reviews"][0]["reply"] == answer["reply"]

    # A changed review drops the answer to the old text, and nobody can answer the old text.
    assert (await write(client, token, 5, "Late, but good")).json()["review"]["reply"] is None
    assert (await client.post(f"{path}/reply", json=answer)).status_code == 409
    page = await page_of(client, business)
    assert page["rating"] == {"average": 5.0, "count": 1}

    gone = await client.post("/bookings/review/remove", json={"token": token})
    assert gone.json()["review"] is None
    assert (await page_of(client, business))["rating"] is None

    booking = await db.scalar(select(Booking).where(Booking.manage_token == token))
    assert booking
    row = {"booking_id": booking.id, "business_id": booking.business_id, "text": ""}
    db.add_all([Review(**row, rating=5, written_at=booking.starts_at) for _ in range(2)])
    with pytest.raises(IntegrityError, match="uq_reviews_booking_id"):
        await db.commit()
    await db.rollback()


@pytest.mark.parametrize(
    "bad", [{"rating": 0}, {"rating": 6}, {"text": "x" * 601}, {"business_id": "x"}]
)
async def test_bad_reviews_are_refused(client: AsyncClient, bad: Json) -> None:
    body = {"token": "x" * 43, "rating": 5, "text": "", **bad}
    assert (await client.post("/bookings/review", json=body)).status_code == 422


async def test_owner_sees_and_changes_only_own_reviews(
    client: AsyncClient, db: AsyncSession
) -> None:
    business = await bookable(client)
    await write(client, await finished(client, db, business))
    [review] = (await own(client))["items"]
    assert "phone" not in str(review)

    await bookable(client)  # Now signed in as somebody else.
    assert (await own(client))["total"] == 0
    path, when = f"/owner/reviews/{review['id']}", {"written_at": review["written_at"]}
    assert (await client.post(f"{path}/reply", json={**when, "reply": "x"})).status_code == 404
    assert (await client.post(f"{path}/report", json={**when, "reason": "xxx"})).status_code == 404
    admin = f"/admin/reviews/{review['id']}/decision"
    assert (await client.post(admin, json={**when, "hidden_for": "abuse"})).status_code == 403
    assert (await client.get("/admin/reviews")).status_code == 403
    client.cookies.clear()
    assert (await client.get("/owner/reviews")).status_code == 401
    assert (await client.get("/admin/reviews")).status_code == 401


async def test_reporting_hides_nothing_until_an_admin_decides(
    client: AsyncClient, db: AsyncSession
) -> None:
    business = await bookable(client)
    token = await finished(client, db, business)
    await write(client, token, 1, "He is at 12 Long Street")
    [review] = (await own(client))["items"]
    path, when = f"/reviews/{review['id']}", {"written_at": review["written_at"]}
    report = {**when, "reason": "Gives my address"}
    assert (await client.post(f"/owner{path}/report", json=report)).status_code == 200
    assert (await client.post(f"/owner{path}/report", json=report)).status_code == 409
    assert (await page_of(client, business))["rating"]["count"] == 1

    owner = await as_admin(client)
    before = (await client.get("/admin/overview")).json()["reviews_reported"]
    waiting = (await client.get("/admin/reviews")).json()
    assert review["id"] in [r["id"] for r in waiting["items"]]
    bad = {**when, "hidden_for": "low_rating"}
    assert (await client.post(f"/admin{path}/decision", json=bad)).status_code == 422
    hide = {**when, "hidden_for": "personal_details"}
    assert (await client.post(f"/admin{path}/decision", json=hide)).status_code == 200
    after = (await client.get("/admin/overview")).json()["reviews_reported"]
    assert after == before - 1

    page = await page_of(client, business)
    assert (page["rating"], page["reviews"]) == (None, [])
    # The customer still sees it and why it is hidden, and cannot get around that.
    seen = (await client.post("/bookings/lookup", json={"token": token})).json()
    assert seen["review"]["hidden_for"] == "personal_details"
    assert (await write(client, token, 1, "Again")).status_code == 409
    assert (await client.post("/bookings/review/remove", json={"token": token})).status_code == 409

    keep = {**when, "hidden_for": None}
    assert (await client.post(f"/admin{path}/decision", json=keep)).status_code == 200
    assert (await page_of(client, business))["rating"]["count"] == 1
    client.cookies.clear()
    client.cookies.update(owner)
    # We decided about this text, so it cannot be reported again.
    assert (await client.post(f"/owner{path}/report", json=report)).status_code == 409

    logged = await db.scalars(select(AuditLog).where(AuditLog.entity_id == review["id"]))
    entries = logged.all()
    assert {e.action for e in entries} >= {"review.written", "review.reported", "review.hidden"}
    assert "Long Street" not in str([e.detail for e in entries])


async def test_admin_can_take_away_a_reply(client: AsyncClient, db: AsyncSession) -> None:
    business = await bookable(client)
    await write(client, await finished(client, db, business))
    [review] = (await own(client))["items"]
    when = {"written_at": review["written_at"]}
    await client.post(f"/owner/reviews/{review['id']}/reply", json={**when, "reply": "Rude"})
    await as_admin(client)
    removed = await client.post(f"/admin/reviews/{review['id']}/remove-reply", json=when)
    assert removed.json()["reply"] is None


async def test_emails_ask_once_and_tell_the_owner(client: AsyncClient, db: AsyncSession) -> None:
    business = await bookable(client)
    token = await finished(client, db, business, email="sipho@example.com")

    async def jobs(kind: str) -> list[Job]:
        rows = await db.scalars(
            select(Job)
            .join(Booking, Booking.id == Job.booking_id)
            .where(Booking.manage_token == token, Job.kind == kind)
        )
        return list(rows)

    [ask] = await jobs("customer_review")
    email = await _email_for(db, ask)
    assert email
    assert email.to == "sipho@example.com"
    assert f"/booking/{token}" in email.body

    await write(client, token, 2, "Late")
    await write(client, token, 3, "Late, but fixed")  # A correction does not mean two emails.
    [tell] = await jobs("owner_review")
    assert await _email_for(db, ask) is None
    news = await _email_for(db, tell)
    assert news
    assert "3 out of 5" in news.subject
    assert "Late, but fixed" in news.body
    assert token not in news.body

    await client.post("/bookings/review/remove", json={"token": token})
    assert await _email_for(db, tell) is None


async def test_no_email_address_means_no_question(client: AsyncClient, db: AsyncSession) -> None:
    business = await bookable(client)
    token = await finished(client, db, business)
    booking = await db.scalar(select(Booking).where(Booking.manage_token == token))
    assert booking
    kinds = await db.scalars(select(Job.kind).where(Job.booking_id == booking.id))
    assert "customer_review" not in kinds.all()
    assert reviews.first_name(booking) == "Sipho"

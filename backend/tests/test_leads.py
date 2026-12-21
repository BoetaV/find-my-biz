import asyncio
import uuid
from datetime import datetime, time, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import LOCAL, local_today, utc_now
from app.core.db import get_sessionmaker
from app.models import AvailabilityRule, Booking, Campaign, ClickEvent, Job, Lead
from app.services.leads import reminder_at
from tests.conftest import log_in
from tests.test_bookings import at, book, bookable, change, first_id

PHONE = {"user-agent": "Mozilla/5.0 (Linux; Android 11; CUBOT X50) Chrome/120 Mobile"}


async def click(client: AsyncClient, shop: dict[str, Any], kind: str, **more: Any) -> Any:
    path = f"/businesses/{shop['slug']}/clicks"
    headers = {**PHONE, **more.pop("headers", {})}
    return await client.post(path, json={"type": kind, **more}, headers=headers)


async def campaign(client: AsyncClient, shop: dict[str, Any], **changes: Any) -> dict[str, Any]:
    """Made by an admin and approved. Leaves the client logged in as before."""
    before = dict(client.cookies)
    await log_in(client, "admin@demo.example")
    body = {
        "business_id": shop["id"],
        "name": "Leaking taps",
        "channel": "facebook",
        "starts_on": str(local_today()),
        "ends_on": str(local_today() + timedelta(days=7)),
        "budget_cents": 50000,
        **changes,
    }
    response = await client.post("/admin/campaigns", json=body)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    # test_promotion.py covers the real way to an approval.
    async with get_sessionmaker()() as session:
        await session.execute(
            update(Campaign)
            .where(Campaign.id == uuid.UUID(result["id"]))
            .values(status="approved", approved_at=utc_now())
        )
        await session.commit()
    client.cookies.clear()
    client.cookies.update(before)
    return result


def visitor(client: AsyncClient) -> dict[str, str]:
    """Log out, and give back the owner's cookies for later."""
    owner = dict(client.cookies)
    client.cookies.clear()
    return owner


def back_to(client: AsyncClient, cookies: dict[str, str]) -> None:
    client.cookies.clear()
    client.cookies.update(cookies)


async def results(client: AsyncClient) -> dict[str, Any]:
    result: dict[str, Any] = (await client.get("/owner/results")).json()
    return result


async def only_lead(client: AsyncClient, view: str = "open") -> dict[str, Any]:
    [lead] = (await client.get("/owner/leads", params={"view": view})).json()["items"]
    result: dict[str, Any] = lead
    return result


async def set_status(client: AsyncClient, lead_id: str, status: str, reason: str | None) -> int:
    body = {"status": status, "lost_reason": reason}
    return (await client.post(f"/owner/leads/{lead_id}/status", json=body)).status_code


# --- Clicks and attribution ---


async def test_clicks_are_counted_apart(client: AsyncClient) -> None:
    shop = await bookable(client)
    owner = visitor(client)
    for kind in ("view", "view", "whatsapp", "book"):
        assert (await click(client, shop, kind)).status_code == 200
    back_to(client, owner)
    seen = await results(client)
    counted = ("views", "whatsapp_taps", "leads", "bookings")
    assert [seen[k] for k in counted] == [2, 1, 0, 0]


@pytest.mark.parametrize(
    "agent",
    ["facebookexternalhit/1.1", "WhatsApp/2.23", "Googlebot/2.1", "meta-externalagent/1.1", ""],
)
async def test_robots_are_not_counted(client: AsyncClient, db: AsyncSession, agent: str) -> None:
    shop = await bookable(client)
    visitor(client)
    response = await click(client, shop, "whatsapp", headers={"user-agent": agent})
    assert response.json()["whatsapp_phone"] == "+27821234567"  # the link itself still works
    query = select(func.count()).where(ClickEvent.business_id == uuid.UUID(shop["id"]))
    assert await db.scalar(query) == 0


async def test_owner_and_admin_visits_are_not_counted(client: AsyncClient) -> None:
    shop = await bookable(client)
    await click(client, shop, "view")
    owner = visitor(client)
    await log_in(client, "admin@demo.example")
    await click(client, shop, "view")
    back_to(client, owner)
    assert (await results(client))["views"] == 0


async def test_too_many_clicks_stop_counting_but_never_block(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "clicks_per_ip", 2)
    shop = await bookable(client)
    owner = visitor(client)
    for _ in range(4):
        assert (await click(client, shop, "whatsapp")).json()["whatsapp_phone"]
    back_to(client, owner)
    assert (await results(client))["whatsapp_taps"] == 2


async def test_ad_click_leads_to_a_booking_credited_to_the_ad(client: AsyncClient) -> None:
    shop = await bookable(client)
    ad = await campaign(client, shop)
    owner = visitor(client)
    landed = await click(client, shop, "view", code=ad["code"].lower())
    assert landed.json()["campaign_code"] == ad["code"]
    cookie = landed.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "Max-Age=604800" in cookie
    # Later taps have no code in the link, and still belong to the ad.
    assert (await click(client, shop, "whatsapp")).json()["campaign_code"] == ad["code"]
    assert (await book(client, shop, at(9))).status_code == 201
    back_to(client, owner)

    seen = await results(client)
    [row] = seen["campaigns"]
    assert [row[k] for k in ("views", "whatsapp_taps", "leads", "bookings")] == [1, 1, 1, 0]
    assert "spend_cents" not in row
    assert await change(client, await first_id(client), "confirmed") == 200
    seen = await results(client)
    assert (seen["bookings"], seen["campaigns"][0]["bookings"]) == (1, 1)
    assert seen["sources"] == [{"source": "facebook", "leads": 1, "bookings": 1}]


async def test_a_code_works_only_for_its_own_business(client: AsyncClient) -> None:
    other = await bookable(client)
    ad = await campaign(client, other)
    shop = await bookable(client)
    owner = visitor(client)
    for code in (ad["code"], "NOPE99", "<script>"):
        response = await click(client, shop, "view", code=code)
        assert response.json()["campaign_code"] is None
        assert "set-cookie" not in response.headers
    client.cookies.set(f"ad_{uuid.UUID(shop['id']).hex}", ad["code"])  # forged
    await book(client, shop, at(9))
    back_to(client, owner)
    assert (await results(client))["sources"] == [
        {"source": "booking_form", "leads": 1, "bookings": 0}
    ]


async def test_hidden_business_has_no_clicks(client: AsyncClient) -> None:
    assert (await click(client, {"slug": "no-such-business"}, "view")).status_code == 404


# --- Leads ---


async def test_a_booking_and_its_lead_move_together(client: AsyncClient) -> None:
    shop = await bookable(client)
    await book(client, shop, at(9), phone="082 555 0001")
    lead = await only_lead(client)
    assert (lead["status"], lead["source"]) == ("new", "booking_form")
    assert (lead["wants"], lead["has_open_booking"]) == ("Fix a leak", True)
    # The booking decides, so the two can never disagree.
    assert await set_status(client, lead["id"], "lost", "price") == 409
    assert (await client.delete(f"/owner/leads/{lead['id']}")).status_code == 409
    booking = await first_id(client)
    await change(client, booking, "confirmed")
    assert (await only_lead(client))["status"] == "booked"
    await change(client, booking, "cancelled")
    closed = await only_lead(client, "closed")
    assert (closed["status"], closed["lost_reason"]) == ("lost", "not_available")


async def test_customer_cancelling_closes_the_lead(client: AsyncClient) -> None:
    shop = await bookable(client)
    token = (await book(client, shop, at(9))).json()["manage_token"]
    await client.post("/bookings/cancel", json={"token": token})
    assert (await only_lead(client, "closed"))["lost_reason"] == "cancelled"


async def test_repeat_contact_is_one_lead(client: AsyncClient, db: AsyncSession) -> None:
    shop = await bookable(client)
    await book(client, shop, at(9), phone="0825550002")
    await book(client, shop, at(10), phone="+27 82 555 0002")
    lead = await only_lead(client)
    # One of the two is declined: the customer still waits for the other.
    await change(client, await first_id(client), "declined")
    assert (await only_lead(client))["status"] == "new"
    # A month later it is a new enquiry.
    old = utc_now() - timedelta(days=31)
    await db.execute(update(Lead).where(Lead.id == lead["id"]).values(last_contact_at=old))
    await db.commit()
    await book(client, shop, at(11), phone="0825550002")
    assert (await client.get("/owner/leads")).json()["total"] == 2


async def test_owner_adds_a_whatsapp_lead_with_the_ad_reference(client: AsyncClient) -> None:
    shop = await bookable(client)
    ad = await campaign(client, shop)
    body = {"name": "Nomsa", "phone": "0825550003", "source": "whatsapp", "wants": "Geyser"}
    bad = await client.post("/owner/leads", json={**body, "code": "WRONG9"})
    assert bad.status_code == 409
    adds = await asyncio.gather(
        *(client.post("/owner/leads", json={**body, "code": ad["code"].lower()}) for _ in range(3))
    )
    assert {r.status_code for r in adds} == {201}
    lead = await only_lead(client)  # three quick taps, one lead
    assert (lead["status"], lead["source"]) == ("contacted", "facebook")
    assert lead["waiting_since"] is None
    assert await set_status(client, lead["id"], "quoted", None) == 200
    assert await set_status(client, lead["id"], "lost", None) == 422
    assert await set_status(client, lead["id"], "new", None) == 409
    assert await set_status(client, lead["id"], "booked", None) == 200
    seen = await results(client)
    # The owner's own "booked" is not a booking we can prove.
    assert (seen["leads"], seen["bookings"]) == (1, 0)
    assert await set_status(client, lead["id"], "lost", "price") == 200
    assert (await client.delete(f"/owner/leads/{lead['id']}")).status_code == 204


async def test_owner_cannot_touch_another_businesss_leads(client: AsyncClient) -> None:
    first = await bookable(client)
    ad = await campaign(client, first)
    await book(client, first, at(9))
    lead = await only_lead(client)
    await bookable(client)  # now logged in as a different owner
    assert (await client.get("/owner/leads")).json() == {"total": 0, "items": []}
    assert await set_status(client, lead["id"], "contacted", None) == 404
    assert (await client.delete(f"/owner/leads/{lead['id']}")).status_code == 404
    seen = await results(client)
    assert (seen["leads"], seen["campaigns"]) == (0, [])
    body = {"name": "Nomsa", "phone": "0825550004", "source": "whatsapp", "code": ad["code"]}
    assert (await client.post("/owner/leads", json=body)).status_code == 409
    client.cookies.clear()
    for path in ("/owner/leads", "/owner/results"):
        assert (await client.get(path)).status_code == 401


async def test_late_answers_and_reply_time(client: AsyncClient, db: AsyncSession) -> None:
    shop = await bookable(client)
    await book(client, shop, at(9))
    lead = await only_lead(client)
    assert lead["is_late"] is False
    waiting = utc_now() - timedelta(hours=25)
    await db.execute(update(Lead).where(Lead.id == lead["id"]).values(waiting_since=waiting))
    await db.commit()
    assert (await only_lead(client))["is_late"] is True
    assert (await results(client))["late_leads"] == 1
    await change(client, await first_id(client), "confirmed")
    seen = await results(client)
    assert (seen["late_leads"], seen["replies"]) == (0, 1)
    assert 1499 <= seen["reply_minutes"] <= 1501


def test_reminder_waits_for_an_hour_of_opening_time() -> None:
    hours = [AvailabilityRule(weekday=d, opens=time(8), closes=time(17)) for d in range(5)]

    def after(day: int, hour: int, minute: int = 0) -> str:
        moment = reminder_at(hours, datetime(2026, 12, day, hour, minute, tzinfo=LOCAL))
        assert moment is not None
        return f"{moment.astimezone(LOCAL):%a %H:%M}"

    assert after(21, 9) == "Mon 10:00"
    assert after(21, 20) == "Tue 09:00"
    assert after(21, 16, 30) == "Tue 08:30"  # half an hour today, the rest tomorrow
    assert after(26, 10) == "Mon 09:00"  # over the weekend
    assert reminder_at([], utc_now()) is None


async def test_reminder_is_sent_only_while_someone_waits(
    client: AsyncClient, db: AsyncSession
) -> None:
    from app.jobs.worker import run_next
    from tests.test_worker import FakeSender

    async def reminders() -> int:
        await db.execute(text("DELETE FROM jobs WHERE kind <> 'owner_lead_waiting'"))
        await db.execute(update(Job).values(run_at=utc_now(), status="queued"))
        await db.commit()
        sender = FakeSender()
        while await run_next(db, sender):
            pass
        assert not any("Sipho" in body or "+27" in body for _, _, body in sender.sent)
        return len(sender.sent)

    await db.execute(text("DELETE FROM jobs"))
    await db.commit()
    await book(client, await bookable(client), at(9))
    assert await reminders() == 1
    await change(client, await first_id(client), "confirmed")
    assert await reminders() == 0


# --- Campaigns and money ---


async def test_cost_per_booking_is_whole_cents(client: AsyncClient, db: AsyncSession) -> None:
    shop = await bookable(client)
    ad = await campaign(client, shop)
    for hour in (8, 9, 10):
        await book(client, shop, at(hour))
    values = {"campaign_id": uuid.UUID(ad["id"]), "status": "confirmed"}
    mine = Booking.business_id == uuid.UUID(shop["id"])
    await log_in(client, "admin@demo.example")
    path, month = f"/admin/campaigns/{ad['id']}/figures", {"month": str(local_today())}
    before = (await client.put(path, json={**month, "spend_cents": 10000})).json()
    assert (before["bookings"], before["cost_per_booking_cents"]) == (0, None)
    await db.execute(update(Booking).where(mine).values(**values))
    await db.commit()
    after = (await client.put(path, json={**month, "spend_cents": 10001})).json()
    assert (after["bookings"], after["cost_per_booking_cents"]) == (3, 3334)
    for wrong in (-1, 10.5, "R100"):
        assert (await client.put(path, json={**month, "spend_cents": wrong})).status_code == 422


async def test_only_admins_manage_campaigns_and_only_for_live_businesses(
    client: AsyncClient,
) -> None:
    shop = await bookable(client)
    assert (await client.get("/admin/campaigns")).status_code == 403
    assert (await client.post("/admin/campaigns", json={})).status_code == 403
    await log_in(client, "admin@demo.example")
    await client.post(
        f"/admin/businesses/{shop['id']}/status", json={"status": "suspended", "note": "x"}
    )
    today = str(local_today())
    body = {"business_id": shop["id"], "name": "Ad", "channel": "qr", "ends_on": today}
    refused = await client.post("/admin/campaigns", json={**body, "starts_on": today})
    assert refused.status_code == 409
    late = str(local_today() + timedelta(days=1))
    assert (
        await client.post("/admin/campaigns", json={**body, "starts_on": late})
    ).status_code == 422

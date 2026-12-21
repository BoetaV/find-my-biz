import uuid
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import LOCAL, local_today, next_month
from app.models import AuditLog, Booking, Job, Photo, Report
from app.services.reports import last_month
from tests.conftest import live_business, log_in
from tests.test_bookings import at, book, bookable, change, first_id
from tests.test_leads import back_to, campaign, click, visitor


def body(**changes: Any) -> dict[str, Any]:
    return {
        "name": "Leaking taps",
        "channel": "facebook",
        "message": "Tap dripping in Jeffreys Bay? Book a time.",
        "starts_on": str(local_today() + timedelta(days=1)),
        "ends_on": str(local_today() + timedelta(days=7)),
        "budget_cents": 50000,
        **changes,
    }


async def as_admin(client: AsyncClient) -> dict[str, str]:
    owner = visitor(client)
    await log_in(client, "admin@demo.example")
    return owner


async def draft(client: AsyncClient, shop: dict[str, Any], **changes: Any) -> dict[str, Any]:
    """With its budget already paid in. test_billing.py covers what happens without."""
    paid = {"amount_cents": 100000, "note": "Paid in for a test"}
    funded = await client.post(f"/admin/businesses/{shop['id']}/ad-money", json=paid)
    assert funded.status_code == 204, funded.text
    response = await client.post(
        "/admin/campaigns", json={"business_id": shop["id"], **body(**changes)}
    )
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


async def send(client: AsyncClient, ad: dict[str, Any]) -> int:
    return (await client.post(f"/admin/campaigns/{ad['id']}/send")).status_code


async def own_ads(client: AsyncClient) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = (await client.get("/owner/campaigns")).json()
    return result


async def answer(client: AsyncClient, ad: dict[str, Any], reply: str, note: str = "") -> int:
    data = {"answer": reply, "note": note, "sent_at": ad["sent_at"]}
    return (await client.post(f"/owner/campaigns/{ad['id']}/answer", json=data)).status_code


async def figures(client: AsyncClient, ad: dict[str, Any], month: date, **values: Any) -> Any:
    data = {"month": str(month), "spend_cents": 0, **values}
    return await client.put(f"/admin/campaigns/{ad['id']}/figures", json=data)


# --- Approval ---


async def test_an_ad_waits_for_the_owner(client: AsyncClient, db: AsyncSession) -> None:
    shop = await live_business(client)
    owner = await as_admin(client)
    ad = await draft(client, shop)
    assert (ad["state"], ad["months"]) == ("draft", [])
    back_to(client, owner)
    assert await own_ads(client) == []  # a draft is ours

    await as_admin(client)
    assert await send(client, ad) == 200
    assert await send(client, ad) == 409
    job = await db.scalar(select(Job).where(Job.campaign_id == uuid.UUID(ad["id"])))
    assert job is not None
    assert job.kind == "owner_approve_ad"

    back_to(client, owner)
    [seen] = await own_ads(client)
    assert (seen["state"], seen["budget_cents"]) == ("sent", 50000)
    assert seen["spend_cents"] == 0
    assert await answer(client, seen, "changes") == 422  # say what to change
    assert await answer(client, seen, "changes", "Wrong price") == 200
    assert await answer(client, seen, "approved") == 409  # already answered

    await as_admin(client)
    path = f"/admin/campaigns/{ad['id']}"
    assert (await client.get(path)).json()["state"] == "changes"
    edited = (await client.put(path, json=body(message="Free quote this week"))).json()
    assert (edited["state"], edited["owner_note"]) == ("draft", "Wrong price")
    assert await send(client, ad) == 200

    back_to(client, owner)
    [again] = await own_ads(client)
    assert await answer(client, seen, "approved") == 409  # that was the old version
    assert await answer(client, again, "approved") == 200
    assert (await own_ads(client))[0]["state"] == "planned"

    # The exact text, dates and budget they agreed to are on record.
    log = await db.scalar(
        select(AuditLog).where(
            AuditLog.entity_id == ad["id"], AuditLog.action == "campaign.approved"
        )
    )
    assert log is not None
    assert log.detail["message"] == "Free quote this week"
    assert log.detail["budget_cents"] == 50000


async def test_editing_takes_the_approval_away(client: AsyncClient) -> None:
    shop = await live_business(client)
    ad = await campaign(client, shop, **body())
    owner = await as_admin(client)
    path = f"/admin/campaigns/{ad['id']}"
    edited = (await client.put(path, json=body(budget_cents=90000))).json()
    assert (edited["state"], edited["approved_at"]) == ("draft", None)
    back_to(client, owner)
    assert await own_ads(client) == []


async def test_a_running_or_stopped_ad_keeps_its_content(client: AsyncClient) -> None:
    shop = await live_business(client)
    ad = await campaign(client, shop, **body(starts_on=str(local_today())))
    await as_admin(client)
    path = f"/admin/campaigns/{ad['id']}"
    assert (await client.put(path, json=body())).status_code == 409
    assert (await client.post(f"{path}/stop")).json()["state"] == "stopped"
    assert (await client.post(f"{path}/stop")).status_code == 409
    assert (await client.put(path, json=body())).status_code == 409
    # What it cost until then still counts.
    assert (await figures(client, ad, local_today(), spend_cents=100)).status_code == 200


@pytest.mark.parametrize(
    "changes",
    [
        {"message": ""},
        {"budget_cents": 0},
        {
            "starts_on": str(local_today() - timedelta(days=9)),
            "ends_on": str(local_today() - timedelta(days=1)),
        },
    ],
)
async def test_unfinished_ads_are_not_sent(client: AsyncClient, changes: dict[str, Any]) -> None:
    shop = await live_business(client)
    await as_admin(client)
    assert await send(client, await draft(client, shop, **changes)) == 409


async def test_a_post_is_free(client: AsyncClient) -> None:
    shop = await live_business(client)
    owner = await as_admin(client)
    paid = {"business_id": shop["id"], **body(kind="post")}
    assert (await client.post("/admin/campaigns", json=paid)).status_code == 422
    back_to(client, owner)
    today = str(local_today())
    post = await campaign(client, shop, **body(kind="post", budget_cents=0, starts_on=today))
    await as_admin(client)
    assert (await figures(client, post, local_today(), spend_cents=1)).status_code == 409
    assert (await figures(client, post, local_today(), reach=300)).status_code == 200


async def test_only_the_businesss_own_photos(client: AsyncClient, db: AsyncSession) -> None:
    shop, other = await live_business(client), await live_business(client)
    photos = [
        Photo(id=uuid.uuid4(), business_id=uuid.UUID(b["id"]), width=800, height=600)
        for b in (shop, other)
    ]
    db.add_all(photos)
    await db.commit()
    await as_admin(client)
    mine = await draft(client, shop, photo_id=str(photos[0].id))
    assert mine["photo"]["id"] == str(photos[0].id)
    theirs = {"business_id": shop["id"], **body(photo_id=str(photos[1].id))}
    assert (await client.post("/admin/campaigns", json=theirs)).status_code == 409


async def test_owners_reach_only_their_own_ads_and_reports(client: AsyncClient) -> None:
    first = await live_business(client)
    await as_admin(client)
    ad = await draft(client, first)
    assert await send(client, ad) == 200
    sent = (await client.get("/admin/campaigns", params={"business_id": first["id"]})).json()
    [ad] = sent["items"]
    month = str(last_month())
    path = f"/admin/reports/{first['id']}/{month}"
    words = {"worked": "Photos", "next_change": "More photos", "publish": True}
    assert (await client.put(path, json=words)).status_code == 200

    await live_business(client)  # now logged in as another owner
    assert await own_ads(client) == []
    assert await answer(client, ad, "approved") == 404
    assert (await client.get("/owner/reports")).json() == []
    assert (await client.get(f"/owner/reports/{month}")).status_code == 404
    for admin_path in ("/admin/campaigns", "/admin/calendar", "/admin/reports", path):
        assert (await client.get(admin_path)).status_code == 403
    assert (await client.put(path, json=words)).status_code == 403
    assert (await client.post(f"/admin/campaigns/{ad['id']}/send")).status_code == 403
    assert (await client.get(f"/admin/campaigns/{ad['id']}")).status_code == 403


# --- Figures, calendar and reports ---


async def test_figures_belong_to_months_it_ran(client: AsyncClient) -> None:
    shop = await live_business(client)
    before = last_month()
    ad = await campaign(client, shop, **body(starts_on=str(before)))
    await as_admin(client)
    assert (await figures(client, ad, before, spend_cents=10000, reach=900)).status_code == 200
    this = local_today().replace(day=1)
    both = (await figures(client, ad, local_today(), spend_cents=2550)).json()
    assert both["months"] == [str(before), str(this)]
    assert [f["spend_cents"] for f in both["figures"]] == [10000, 2550]
    assert both["spend_cents"] == 12550
    corrected = (await figures(client, ad, before, spend_cents=9000)).json()
    assert corrected["spend_cents"] == 11550
    for month in (before - timedelta(days=1), next_month(this)):
        assert (await figures(client, ad, month)).status_code == 409
    assert (await figures(client, ad, this, reach=-1)).status_code == 422
    waiting = await draft(client, shop)
    assert (await figures(client, waiting, this)).status_code == 409


async def test_calendar(client: AsyncClient) -> None:
    shop = await live_business(client)
    ad = await campaign(client, shop, **body())
    await as_admin(client)
    planned = await draft(client, shop, name="Second")
    stopped = await draft(client, shop)
    await client.post(f"/admin/campaigns/{stopped['id']}/stop")

    async def shown(month: date) -> dict[str, str]:
        rows = (await client.get("/admin/calendar", params={"month": str(month)})).json()
        return {r["id"]: r["state"] for r in rows if r["business_name"] == shop["name"]}

    month = date.fromisoformat(ad["starts_on"])
    assert await shown(month) == {ad["id"]: "planned", planned["id"]: "draft"}
    assert await shown(month + timedelta(days=100)) == {}


async def test_monthly_report(client: AsyncClient, db: AsyncSession) -> None:
    shop = await bookable(client)
    before = last_month()
    ad = await campaign(client, shop, **body(starts_on=str(before)))
    owner = visitor(client)
    await click(client, shop, "view", code=ad["code"])
    await book(client, shop, at(9))
    back_to(client, owner)
    assert await change(client, await first_id(client), "confirmed") == 200
    # Put the booking in last month. The click stays in this one.
    midmonth = datetime.combine(before + timedelta(days=9), datetime.min.time(), LOCAL)
    await db.execute(
        update(Booking)
        .where(Booking.business_id == uuid.UUID(shop["id"]))
        .values(created_at=midmonth)
    )
    await db.commit()

    await as_admin(client)
    await figures(client, ad, before, spend_cents=15001, reach=1200, link_clicks=40)
    await figures(client, ad, local_today(), spend_cents=99999)
    path = f"/admin/reports/{shop['id']}/{before}"
    report = (await client.get(path)).json()["report"]
    assert (report["spend_cents"], report["ad_bookings"]) == (15001, 1)
    assert report["cost_per_booking_cents"] == 15001
    [row] = report["ads"]
    assert (row["views"], row["bookings"], row["reach"], row["link_clicks"]) == (0, 1, 1200, 40)

    async def state() -> str:
        rows = (await client.get("/admin/reports", params={"month": str(before)})).json()
        return str(next(r["state"] for r in rows if r["business_id"] == shop["id"]))

    assert await state() == "to_write"
    words = {"worked": "The tap photo", "next_change": "We try a geyser ad"}
    assert (await client.put(path, json={**words, "worked": ""})).status_code == 422
    assert (await client.put(path, json=words)).status_code == 200
    assert await state() == "draft"
    back_to(client, owner)
    assert (await client.get("/owner/reports")).json() == []
    assert (await client.get(f"/owner/reports/{before}")).status_code == 404

    await as_admin(client)
    for _ in range(2):  # publishing again corrects the text, and sends no second email
        assert (await client.put(path, json={**words, "publish": True})).status_code == 200
    assert await state() == "published"
    emails = await db.scalar(
        select(func.count())
        .select_from(Job)
        .join(Report, Report.id == Job.report_id)
        .where(Report.business_id == uuid.UUID(shop["id"]))
    )
    assert emails == 1
    back_to(client, owner)
    assert (await client.get("/owner/reports")).json() == [str(before)]
    seen = await client.get(f"/owner/reports/{before}")
    assert seen.json()["worked"] == "The tap photo"
    # They pay for their ads, so they see what each one cost.
    assert seen.json()["ads"][0]["spend_cents"] == 15001
    assert seen.json()["cost_per_booking_cents"] == 15001


async def test_a_month_is_reported_when_it_is_over(client: AsyncClient) -> None:
    shop = await live_business(client)
    await as_admin(client)
    path = f"/admin/reports/{shop['id']}/{local_today()}"
    words = {"worked": "Too early", "next_change": "Nothing"}
    assert (await client.get(path)).json()["can_publish"] is False
    assert (await client.put(path, json=words)).status_code == 200
    assert (await client.put(path, json={**words, "publish": True})).status_code == 409
    missing = f"/admin/reports/{uuid.uuid4()}/{local_today()}"
    assert (await client.get(missing)).status_code == 404


async def test_overview_counts_what_waits_for_us(client: AsyncClient) -> None:
    async def waiting() -> tuple[int, int]:
        data = (await client.get("/admin/overview")).json()
        return data["ads_to_change"], data["reports_to_write"]

    await log_in(client, "admin@demo.example")
    ads, reports = await waiting()
    shop = await live_business(client)
    await campaign(client, shop, **body(starts_on=str(last_month())))
    owner = await as_admin(client)
    assert await send(client, await draft(client, shop)) == 200
    back_to(client, owner)
    assert await answer(client, (await own_ads(client))[0], "changes", "Other photo") == 200
    await as_admin(client)
    assert await waiting() == (ads + 1, reports + 1)

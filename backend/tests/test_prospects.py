import uuid
from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app import add_prospects
from app.core.clock import local_today
from app.models import Business, Lead, Prospect, User
from app.schemas.prospect import ProspectIn
from app.services.prospects import forget_quiet
from tests.conftest import live_business, log_in, register_owner

BROWSER = {"user-agent": "Mozilla/5.0 (Linux; Android 11) Chrome/120 Mobile"}


def prospect(**changes: Any) -> dict[str, Any]:
    return {
        "business_name": "Bongani Roofing",
        "trade": "roofers",
        "town": "despatch",
        "contact_name": "Bongani",
        "phone": f"073{uuid.uuid4().int % 10**7:07d}",
        "source": "referral",
        "found_on": str(local_today()),
        "next_action_on": str(local_today()),
        **changes,
    }


@pytest.fixture
async def admin(client: AsyncClient) -> AsyncClient:
    await log_in(client, "admin@demo.example")
    return client


async def add(admin: AsyncClient, **changes: Any) -> dict[str, Any]:
    response = await admin.post("/admin/prospects", json=prospect(**changes))
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


async def test_score_and_follow_up(admin: AsyncClient) -> None:
    best = await add(admin, is_busy=True, no_online_booking=True)
    assert (best["score"], best["is_due"]) == (100, True)
    tomorrow = str(local_today() + timedelta(days=1))
    other = await add(admin, town="mthatha", source="signage", next_action_on=tomorrow)
    assert (other["score"], other["is_due"]) == (30, False)
    due = (await admin.get("/admin/prospects", params={"due": True, "limit": 100})).json()
    ids = [item["id"] for item in due["items"]]
    assert best["id"] in ids
    assert other["id"] not in ids


@pytest.mark.parametrize(
    "changes",
    [
        {"next_action_on": None},
        {"source": "scraped"},
        {"consent": "given"},
        {"phone": "123"},
    ],
)
async def test_incomplete_prospects_are_refused(
    admin: AsyncClient, changes: dict[str, Any]
) -> None:
    response = await admin.post("/admin/prospects", json=prospect(**changes))
    assert response.status_code == 422


async def test_do_not_contact_is_permanent(admin: AsyncClient) -> None:
    saved = await add(admin, notes="Met at the hardware store")
    path = f"/admin/prospects/{saved['id']}"
    body = prospect(phone=saved["phone"], stage="do_not_contact", notes="Met at the store")
    stopped = (await admin.put(path, json=body)).json()
    assert (stopped["consent"], stopped["next_action_on"]) == ("refused", None)
    assert (stopped["contact_name"], stopped["notes"]) == ("", "")
    again = await admin.put(path, json={**body, "stage": "contacted"})
    assert again.status_code == 409
    assert (await admin.delete(path)).status_code == 409
    readd = await admin.post("/admin/prospects", json=prospect(phone=saved["phone"]))
    assert readd.status_code == 409
    assert "not to contact" in readd.json()["detail"]


async def test_consent_may_be_asked_once(admin: AsyncClient) -> None:
    saved = await add(admin, consent="asked")
    assert saved["consent_on"] == str(local_today())
    path = f"/admin/prospects/{saved['id']}"
    base = prospect(phone=saved["phone"])
    assert (await admin.put(path, json={**base, "consent": "refused"})).status_code == 200
    assert (await admin.put(path, json={**base, "consent": "asked"})).status_code == 409
    assert (await admin.put(path, json={**base, "consent": "unknown"})).status_code == 409
    given = {**base, "consent": "given", "consent_note": "Phoned us on Monday and said yes"}
    assert (await admin.put(path, json=given)).status_code == 200


async def test_prospects_and_leads_never_mix(admin: AsyncClient, db: AsyncSession) -> None:
    saved = await add(admin)
    assert await db.scalar(select(Lead).where(Lead.customer_phone == saved["phone"])) is None
    same = await admin.post("/admin/prospects", json=prospect(phone=saved["phone"]))
    assert "already on the list" in same.json()["detail"]
    assert (await admin.delete(f"/admin/prospects/{saved['id']}")).status_code == 204


async def test_owners_cannot_see_prospects(client: AsyncClient) -> None:
    await register_owner(client)
    for path in ("/admin/prospects", "/admin/overview"):
        assert (await client.get(path)).status_code == 403
    assert (await client.post("/admin/prospects", json=prospect())).status_code == 403
    client.cookies.clear()
    assert (await client.get("/admin/prospects")).status_code == 401


async def test_quiet_prospects_are_forgotten_after_a_year(
    admin: AsyncClient, db: AsyncSession
) -> None:
    saved = {
        "quiet": await add(admin),
        "keen": await add(admin, stage="interested"),
        "never": await add(admin, stage="do_not_contact"),
        "recent": await add(admin),
    }
    old = [saved[k]["id"] for k in ("quiet", "keen", "never")]
    await db.execute(
        text(
            "UPDATE prospects SET updated_at = now() - interval '366 days'"
            " WHERE id = ANY(CAST(:ids AS uuid[]))"
        ),
        {"ids": old},
    )
    await forget_quiet(db)
    await db.commit()
    left = {str(i) for i in await db.scalars(select(Prospect.id))}
    assert {name for name, row in saved.items() if row["id"] in left} == {"keen", "never", "recent"}


async def test_overview(client: AsyncClient) -> None:
    await live_business(client, trade="painters", areas=["despatch"])
    client.cookies.clear()
    search = {"trade": "tilers", "place": "kariega"}
    for body in (
        search,
        search,
        {**search, "trade": "wizards"},
        {**search, "trade": "electricians"},
    ):
        response = await client.post("/searches", json=body, headers=BROWSER)
        assert response.status_code == 204
    robot = {"user-agent": "Googlebot/2.1"}
    await client.post("/searches", json=search, headers=robot)

    await log_in(client, "admin@demo.example")
    await add(client)
    seen = (await client.get("/admin/overview")).json()
    assert seen["due_today"] >= 1
    assert not [m for m in seen["missed_searches"] if m["trade"] == "Electricians"]
    assert {"trade": "Tilers", "place": "Kariega", "count": 2} in seen["missed_searches"]
    [despatch] = [row for row in seen["coverage"] if row["town"] == "Despatch"]
    counts = dict(zip(seen["core_trades"], despatch["counts"], strict=True))
    assert counts["Painters"] >= 1
    assert counts["Cleaners"] == 0


async def test_private_list_can_be_loaded_twice(client: AsyncClient, db: AsyncSession) -> None:
    boss = await db.scalar(select(User).where(User.email == "admin@demo.example"))
    assert boss
    name = f"Own Page Plumbing {uuid.uuid4().hex[:6]}"
    rows = [
        ProspectIn.model_validate(
            prospect(business_name=name, trade="plumbers", source="own_page", notes="Their website")
        )
    ]
    assert await add_prospects.add(db, boss, rows) == (1, 0)
    assert await add_prospects.add(db, boss, rows) == (0, 1)
    saved = await db.scalar(select(Prospect).where(Prospect.phone == rows[0].phone))
    assert saved
    assert (saved.stage, saved.consent) == ("identified", "unknown")
    # It is on our list only: the public finds nothing.
    assert await db.scalar(select(Business.id).where(Business.name == name)) is None
    found = await client.get("/search", params={"trade": "plumbers", "place": "despatch"})
    assert found.status_code == 200
    assert name not in found.text


async def test_loading_leaves_do_not_contact_alone(admin: AsyncClient, db: AsyncSession) -> None:
    known = await add(admin)
    stop = prospect(phone=known["phone"], stage="do_not_contact", next_action_on=None)
    assert (await admin.put(f"/admin/prospects/{known['id']}", json=stop)).status_code == 200
    boss = await db.scalar(select(User).where(User.email == "admin@demo.example"))
    assert boss
    again = ProspectIn.model_validate(prospect(phone=known["phone"], source="own_page"))
    assert await add_prospects.add(db, boss, [again]) == (0, 1)
    row = await db.scalar(select(Prospect).where(Prospect.phone == known["phone"]))
    assert row
    assert row.stage == "do_not_contact"

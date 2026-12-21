import uuid
from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import local_today
from app.models import AuditLog, Verification
from tests.conftest import live_business, log_in, profile, register_owner


async def test_save_keeps_service_ids_and_exact_cents(client: AsyncClient) -> None:
    await register_owner(client)
    body = profile()
    first = (await client.put("/owner/business", json=body)).json()
    assert first["status"] == "draft"
    assert first["whatsapp_phone"] == "+27821234567"
    assert first["services"][0]["price_cents"] == 45050

    quote = {"name": "New geyser", "price_type": "quote"}
    renamed = {**first["services"][0], "name": "Fix a tap"}
    second = (
        await client.put("/owner/business", json={**body, "services": [quote, renamed]})
    ).json()
    assert [s["name"] for s in second["services"]] == ["New geyser", "Fix a tap"]
    assert second["services"][1]["id"] == first["services"][0]["id"]
    assert (await client.get("/owner/business")).json() == second


@pytest.mark.parametrize(
    "changes",
    [
        {"services": [{"name": "Leak", "price_type": "fixed"}]},
        {"services": [{"name": "Leak", "price_type": "quote", "price_cents": 100}]},
        {"services": [{"name": "Leak", "price_type": "fixed", "price_cents": 10.5}]},
        {"services": [{"name": "Leak", "price_type": "fixed", "price_cents": 0}]},
        {"hours": [{"weekday": 0, "opens": "17:00", "closes": "08:00"}]},
        {"hours": [{"weekday": 0, "opens": "08:00", "closes": "17:00"}] * 2},
        {"trades": []},
        {"areas": []},
        {"whatsapp_phone": "123"},
        {"status": "active"},
        {"owner_id": str(uuid.uuid4())},
    ],
)
async def test_bad_profiles_are_refused(client: AsyncClient, changes: dict[str, Any]) -> None:
    await register_owner(client)
    assert (await client.put("/owner/business", json=profile(**changes))).status_code == 422


@pytest.mark.parametrize("changes", [{"trades": ["wizards"]}, {"areas": ["eastern-cape"]}])
async def test_choices_must_exist(client: AsyncClient, changes: dict[str, Any]) -> None:
    await register_owner(client)
    assert (await client.put("/owner/business", json=profile(**changes))).status_code == 409


async def test_same_name_gets_its_own_link(client: AsyncClient) -> None:
    body, slugs = profile(), set()
    for _ in range(2):
        await register_owner(client)
        slugs.add((await client.put("/owner/business", json=body)).json()["slug"])
    assert len(slugs) == 2


async def test_unfinished_profile_cannot_be_submitted(client: AsyncClient) -> None:
    await register_owner(client)
    assert (await client.post("/owner/business/submit")).status_code == 404
    saved = (await client.put("/owner/business", json=profile(services=[], hours=[]))).json()
    assert saved["missing"] == ["services", "hours"]
    assert (await client.post("/owner/business/submit")).status_code == 409


async def test_only_live_businesses_are_public(client: AsyncClient) -> None:
    await register_owner(client)
    # No other test uses this trade in this town, so the business is always on the first page of the search.
    saved = (await client.put("/owner/business", json=profile(trades=["locksmiths"]))).json()
    public, status = f"/businesses/{saved['slug']}", f"/admin/businesses/{saved['id']}/status"

    async def visible() -> bool:
        found = (await client.get("/search?trade=locksmiths&place=jeffreys-bay&limit=50")).json()
        in_search = saved["slug"] in [b["slug"] for b in found["businesses"]]
        in_sitemap = saved["slug"] in [
            b["slug"] for b in (await client.get("/sitemap")).json()["businesses"]
        ]
        on_page = (await client.get(public)).status_code == 200
        assert in_search == in_sitemap == on_page
        return on_page

    assert not await visible()
    await client.post("/owner/business/submit")
    assert not await visible()
    await log_in(client, "admin@demo.example")
    assert (await client.post(status, json={"status": "active"})).status_code == 200
    assert await visible()
    assert (await client.post(status, json={"status": "suspended"})).status_code == 409
    response = await client.post(status, json={"status": "suspended", "note": "Complaint"})
    assert response.status_code == 200
    assert not await visible()


async def test_sent_back_with_a_note_and_logged(client: AsyncClient, db: AsyncSession) -> None:
    await register_owner(client)
    cookies = dict(client.cookies)
    saved = (await client.put("/owner/business", json=profile())).json()
    status = f"/admin/businesses/{saved['id']}/status"
    await log_in(client, "admin@demo.example")
    assert (await client.post(status, json={"status": "active"})).status_code == 409  # a draft

    client.cookies.clear()
    client.cookies.update(cookies)
    await client.post("/owner/business/submit")
    await log_in(client, "admin@demo.example")
    await client.post(status, json={"status": "draft", "note": "Add your area"})
    client.cookies.clear()
    client.cookies.update(cookies)
    assert (await client.get("/owner/business")).json()["review_note"] == "Add your area"

    logs = await db.scalars(
        select(AuditLog)
        .where(AuditLog.entity_id == saved["id"], AuditLog.action == "business.status")
        .order_by(AuditLog.id)
    )
    assert [(row.detail["old"], row.detail["new"]) for row in logs] == [
        ("draft", "pending"),
        ("pending", "draft"),
    ]


async def test_name_is_fixed_after_approval(client: AsyncClient) -> None:
    live = await live_business(client)
    renamed = await client.put("/owner/business", json=profile(name="Someone Else"))
    assert renamed.status_code == 409
    same = await client.put("/owner/business", json=profile(name=live["name"], description="New"))
    assert (same.status_code, same.json()["status"]) == (200, "active")


async def test_public_profile_hides_private_details(client: AsyncClient) -> None:
    number = [{"type": "plumbing", "registration_number": "PIRB-778899"}]
    live = await live_business(client, registrations=number)
    response = await client.get(f"/businesses/{live['slug']}")
    assert "PIRB-778899" not in response.text
    assert not {"id", "owner_email", "registrations", "review_note"} & set(response.json())


async def test_verified_badge_needs_a_current_check(client: AsyncClient, db: AsyncSession) -> None:
    number = [{"type": "plumbing", "registration_number": "PIRB-1"}]
    live = await live_business(client, registrations=number)
    owner = dict(client.cookies)
    registration = live["registrations"][0]["id"]
    check = f"/admin/registrations/{registration}/check"

    async def badges() -> list[str]:
        page = (await client.get(f"/businesses/{live['slug']}")).json()
        return [v["type"] for v in page["verified"]]

    assert await badges() == []
    assert (await client.post(check, json={"verified": True})).status_code == 403
    await log_in(client, "admin@demo.example")
    yesterday = str(local_today() - timedelta(days=1))
    for body in ({"verified": True}, {"verified": True, "expires_on": yesterday}):
        assert (await client.post(check, json=body)).status_code == 409
    good = {"verified": True, "expires_on": str(local_today())}
    assert (await client.post(check, json=good)).status_code == 200
    assert await badges() == ["plumbing"]

    # It disappears by itself when it expires.
    await db.execute(
        update(Verification)
        .where(Verification.id == uuid.UUID(registration))
        .values(expires_on=local_today() - timedelta(days=1))
    )
    await db.commit()
    assert await badges() == []

    # A changed number loses the old check.
    await client.post(check, json=good)
    client.cookies.clear()
    client.cookies.update(owner)
    changed = [{"type": "plumbing", "registration_number": "PIRB-2"}]
    await client.put("/owner/business", json=profile(name=live["name"], registrations=changed))
    assert await badges() == []

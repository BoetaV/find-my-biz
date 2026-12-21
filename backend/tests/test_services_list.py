"""Service lists, the second trade, and jobs that are not in a list."""

from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import local_today
from app.models import AuditLog
from app.seed_data import SERVICES, TRADES
from tests.conftest import live_business, log_in, profile, register_owner

WEEK = [{"weekday": day, "opens": "08:00", "closes": "17:00"} for day in range(7)]


async def listed(client: AsyncClient, trade: str) -> dict[str, str]:
    """The services of a trade: slug to id."""
    for category in (await client.get("/trades")).json():
        for item in category["trades"]:
            if item["slug"] == trade:
                return {s["slug"]: s["id"] for s in item["services"]}
    raise AssertionError(trade)


def test_every_trade_has_a_list_without_repeats() -> None:
    names = [name for group in TRADES.values() for name in group]
    assert sorted(names) == sorted(SERVICES)
    for trade, services in SERVICES.items():
        assert len(services) >= 5, trade
        assert len({s.lower() for s in services}) == len(services), trade


async def test_a_listed_service_takes_the_name_in_the_list(client: AsyncClient) -> None:
    jobs = await listed(client, "plumbers")
    await register_owner(client)
    service = {"trade_service_id": jobs["repair-leak"], "name": "x y", "price_type": "quote"}
    saved = await client.put("/owner/business", json=profile(services=[service]))
    assert saved.status_code == 200, saved.text
    assert saved.json()["services"][0]["name"] == "Repair leak"

    twice = await client.put("/owner/business", json=profile(services=[service, service]))
    assert twice.status_code == 422


async def test_services_come_only_from_the_owners_own_trades(client: AsyncClient) -> None:
    jobs = await listed(client, "electricians")
    await register_owner(client)
    wire = {"trade_service_id": jobs["install-lights-or-plugs"], "name": "xx"} | {
        "price_type": "quote"
    }
    # Asking for the second trade is not enough: it must be approved first.
    for body in (profile(services=[wire]), profile(services=[wire], second_trade="electricians")):
        refused = await client.put("/owner/business", json=body)
        assert refused.status_code == 409, refused.text
        assert "list of your trade" in refused.json()["detail"]


async def test_a_second_trade_counts_only_after_approval(
    client: AsyncClient, db: AsyncSession
) -> None:
    area = {"areas": ["port-st-johns"]}
    business = await live_business(client, trade="hairdressers", **area)
    owner = dict(client.cookies)
    body = profile(name=business["name"], trade="hairdressers", second_trade="barbers", **area)
    asked = (await client.put("/owner/business", json=body)).json()
    assert asked["second_trade_status"] == "pending"
    assert [t["slug"] for t in asked["trades"]] == ["hairdressers"]
    search = {"trade": "barbers", "place": "port-st-johns"}
    assert (await client.get("/search", params=search)).json()["total"] == 0

    # An owner cannot decide about their own request.
    url = f"/admin/businesses/{business['id']}/second-trade"
    assert (await client.post(url, json={"approved": True})).status_code == 403

    await log_in(client, "admin@demo.example")
    assert (await client.get("/admin/overview")).json()["second_trades"] >= 1
    first = (await client.get("/admin/businesses", params={"limit": 100})).json()["items"]
    assert business["id"] in [b["id"] for b in first]
    done = await client.post(url, json={"approved": True})
    assert done.status_code == 200, done.text
    assert (await client.post(url, json={"approved": False})).status_code == 409
    assert (await client.get("/search", params=search)).json()["total"] == 1
    log = await db.scalar(
        select(AuditLog.detail).where(
            AuditLog.entity_id == business["id"], AuditLog.action == "business.second_trade"
        )
    )
    assert log == {"trade": "barbers", "result": "approved"}

    # Saving again keeps the approval. Asking for another trade starts over.
    client.cookies.clear()
    client.cookies.update(owner)
    again = (await client.put("/owner/business", json=body)).json()
    assert [t["slug"] for t in again["trades"]] == ["barbers", "hairdressers"]
    other = (
        await client.put("/owner/business", json={**body, "second_trade": "nails-beauty"})
    ).json()
    assert other["second_trade_status"] == "pending"
    assert (await client.get("/search", params=search)).json()["total"] == 0


async def test_a_refused_second_trade_stays_refused(client: AsyncClient) -> None:
    await register_owner(client)
    owner = dict(client.cookies)
    body = profile(second_trade="gas-installers")
    business = (await client.put("/owner/business", json=body)).json()
    await log_in(client, "admin@demo.example")
    url = f"/admin/businesses/{business['id']}/second-trade"
    assert (await client.post(url, json={"approved": False})).status_code == 200
    client.cookies.clear()
    client.cookies.update(owner)
    saved = (await client.put("/owner/business", json=body)).json()
    assert saved["second_trade_status"] == "refused"
    assert [t["slug"] for t in saved["trades"]] == ["plumbers"]


async def test_the_main_trade_is_locked_after_approval(client: AsyncClient) -> None:
    business = await live_business(client)
    body = profile(name=business["name"], trade="electricians")
    refused = await client.put("/owner/business", json=body)
    assert refused.status_code == 409
    same = await client.put("/owner/business", json=profile(second_trade="plumbers"))
    assert same.status_code == 422


async def test_search_by_service(client: AsyncClient) -> None:
    jobs = await listed(client, "tilers")

    def tiler(slug: str, cents: int) -> dict[str, Any]:
        price = {"price_type": "fixed", "price_cents": cents}
        return {
            "trade": "tilers",
            "areas": ["matatiele"],
            "services": [
                {"trade_service_id": jobs[slug], "name": "xx", **price},
                {"name": "Mosaic art", "price_type": "fixed", "price_cents": 100},
            ],
        }

    await live_business(client, **tiler("tile-floor", 90000))
    await live_business(client, **tiler("renew-grout", 50000))
    where = {"trade": "tilers", "place": "matatiele"}
    everyone = (await client.get("/search", params=where)).json()
    assert everyone["total"] == 2
    assert everyone["indexable"] is True
    # Only services that somebody here offers, in the order of the list.
    assert [s["slug"] for s in everyone["services"]] == ["tile-floor", "renew-grout"]

    found = (await client.get("/search", params={**where, "service": "renew-grout"})).json()
    assert found["total"] == 1
    assert found["service"]["name"] == "Renew grout"
    assert found["businesses"][0]["service"]["price_cents"] == 50000
    assert found["indexable"] is False
    assert len(found["services"]) == 2

    # Nobody in this town does it, so we point to the town where somebody does.
    empty = {"trade": "tilers", "place": "komani", "service": "renew-grout"}
    nearby = (await client.get("/search", params=empty)).json()["nearby"]
    assert [p["slug"] for p in nearby] == ["matatiele"]
    wrong = await client.get("/search", params={**where, "service": "repair-leak"})
    assert wrong.status_code == 404


async def test_booking_something_else(client: AsyncClient) -> None:
    business = await live_business(client, hours=WEEK)
    url = f"/businesses/{business['slug']}"
    day = str(local_today() + timedelta(days=3))
    free = (await client.get(f"{url}/slots", params={"from": day, "days": 1})).json()
    booking = {
        "service_id": None,
        "starts_at": free[0]["starts"][0],
        "name": "Thandi Test",
        "phone": "0835550199",
        "suburb": "Walmer",
        "details": "short",
    }
    assert (await client.post(f"{url}/bookings", json=booking)).status_code == 422
    booking["details"] = "The outside tap was knocked off the wall"
    sent = await client.post(f"{url}/bookings", json=booking)
    assert sent.status_code == 201, sent.text
    token = sent.json()["manage_token"]
    seen = (await client.post("/bookings/lookup", json={"token": token})).json()
    assert (seen["service_name"], seen["price_type"]) == ("Something else", "quote")
    # It was never saved as a service of the business.
    assert len((await client.get(url)).json()["services"]) == 1

    body = profile(name=business["name"], other_jobs=False, hours=WEEK)
    assert (await client.put("/owner/business", json=body)).status_code == 200
    assert (await client.get(f"{url}/slots")).status_code == 404
    assert (await client.post(f"{url}/bookings", json=booking)).status_code == 404


@pytest.mark.parametrize("name", ["Paint a mural", "PAINT A MURAL"])
async def test_an_admin_adds_what_owners_typed(client: AsyncClient, name: str) -> None:
    typed = {"name": "Paint a Mural", "price_type": "quote"}
    business = await live_business(client, trade="painters", services=[typed])
    owner = dict(client.cookies)
    new = {"trade": "painters", "name": name}
    assert (await client.post("/admin/trade-services", json=new)).status_code == 403

    await log_in(client, "admin@demo.example")
    rows = (await client.get("/admin/overview")).json()["typed_services"]
    assert "Paint a Mural" in [r["name"] for r in rows if r["trade_slug"] == "painters"]
    added = await client.post("/admin/trade-services", json=new)
    assert added.status_code == 200, added.text
    rows = (await client.get("/admin/overview")).json()["typed_services"]
    assert "paint a mural" not in [r["name"].lower() for r in rows]

    # The second time the service is on the list already, and is not added again.
    assert (await listed(client, "painters"))["paint-a-mural"] == added.json()["id"]
    client.cookies.clear()
    client.cookies.update(owner)
    [service] = (await client.get("/owner/business")).json()["services"]
    assert service["trade_service_id"] == added.json()["id"]
    assert service["id"] == business["services"][0]["id"]

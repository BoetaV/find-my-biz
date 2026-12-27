import io
import uuid
from pathlib import Path
from typing import Any

import pytest
from httpx import AsyncClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import demo
from app.core.config import get_settings
from app.models import Booking, ClickEvent, Lead, Photo
from tests.conftest import DEMO_PASSWORD, live_business, log_in, profile, register_owner

PNG = "/owner/pictures/logo"


def picture(size: tuple[int, int] = (400, 100), *, clear: bool = False) -> bytes:
    out = io.BytesIO()
    colour = (20, 56, 166, 0) if clear else (20, 56, 166, 255)
    Image.new("RGBA", size, colour).save(out, "PNG")
    return out.getvalue()


async def public(client: AsyncClient, business: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = (await client.get(f"/businesses/{business['slug']}")).json()
    return result


async def test_logo_and_price_list_stand_apart_from_photos_of_work(client: AsyncClient) -> None:
    business = await live_business(client)
    logo = await client.put(PNG, content=picture(clear=True))
    assert logo.status_code == 200, logo.text
    flyer = await client.put("/owner/pictures/flyer", content=picture((100, 150)))
    seen = await public(client, business)
    assert seen["logo"]["id"] == logo.json()["id"]
    assert seen["flyer"]["id"] == flyer.json()["id"]
    assert seen["photos"] == []  # neither is a photo of their work

    served = await client.get(f"/photos/{logo.json()['id']}")
    assert Image.open(io.BytesIO(served.content)).has_transparency_data


async def test_a_new_logo_takes_the_place_of_the_old_one(client: AsyncClient) -> None:
    business = await live_business(client)
    old = (await client.put(PNG, content=picture())).json()["id"]
    new = (await client.put(PNG, content=picture((200, 100)))).json()["id"]
    assert (await public(client, business))["logo"]["id"] == new
    assert (await client.get(f"/photos/{old}")).status_code == 404
    assert (await client.delete(PNG)).status_code == 204
    assert (await public(client, business))["logo"] is None
    assert (await client.get(f"/photos/{new}")).status_code == 404
    assert (await client.put(PNG, content=b"not a picture")).status_code == 409
    assert (await client.put("/owner/pictures/work", content=picture())).status_code == 422


async def test_pictures_of_services(client: AsyncClient, db: AsyncSession) -> None:
    business = await live_business(client)
    [service] = business["services"]
    path = f"/owner/services/{service['id']}/picture"
    photo = (await client.put(path, content=picture())).json()["id"]
    [shown] = (await public(client, business))["services"]
    assert shown["photo"]["id"] == photo

    # Saving the profile keeps the picture. Removing the service removes it too.
    same = profile(
        name=business["name"], services=[{**profile()["services"][0], "id": shown["id"]}]
    )
    saved = (await client.put("/owner/business", json=same)).json()
    assert saved["services"][0]["photo"]["id"] == photo
    other = profile(name=business["name"], services=[{"name": "New job", "price_type": "quote"}])
    assert (await client.put("/owner/business", json=other)).status_code == 200
    assert await db.scalar(select(Photo).where(Photo.id == uuid.UUID(photo))) is None
    assert (await client.get(f"/photos/{photo}")).status_code == 404


async def test_an_owner_cannot_touch_pictures_of_another_business(client: AsyncClient) -> None:
    victim = await live_business(client)
    path = f"/owner/services/{victim['services'][0]['id']}/picture"
    photo = (await client.put(path, content=picture())).json()["id"]
    await live_business(client)
    assert (await client.put(path, content=picture())).status_code == 404
    assert (await client.delete(path)).status_code == 404
    [shown] = (await public(client, victim))["services"]
    assert shown["photo"]["id"] == photo
    client.cookies.clear()
    assert (await client.put(PNG, content=picture())).status_code == 401


async def test_price_per_hour(client: AsyncClient) -> None:
    hourly = {"name": "Repairs", "price_type": "from", "price_cents": 39000, "per_hour": True}
    fixed = {"name": "Service", "price_type": "from", "price_cents": 65000}
    business = await live_business(client, services=[hourly, fixed], areas=["matatiele"])
    shown = (await public(client, business))["services"]
    assert [s["per_hour"] for s in shown] == [True, False]
    here = {"trade": "plumbers", "place": "matatiele"}
    found = await client.get("/search", params={**here, "limit": 50})
    [card] = [b for b in found.json()["businesses"] if b["slug"] == business["slug"]]
    assert card["from_price_cents"] == 65000  # an hour is not the price of a job

    without = {"name": "Repairs", "price_type": "quote", "per_hour": True}
    for services in ([without], [{**hourly, "featured": True}, {**fixed, "featured": True}]):
        refused = await client.put("/owner/business", json=profile(services=services))
        assert refused.status_code == 422


async def test_picture_for_shared_links(client: AsyncClient) -> None:
    business = await live_business(client)
    path = f"/businesses/{business['slug']}/share-image"
    assert (await client.get(path)).status_code == 404  # nothing to show yet
    await client.put(PNG, content=picture())
    await client.put(
        f"/owner/services/{business['services'][0]['id']}/picture", content=picture(clear=True)
    )
    made = await client.get(path)
    assert made.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(made.content)).size == (1200, 630)


async def test_own_links_count_what_they_bring_in(client: AsyncClient) -> None:
    business = await live_business(client)
    links = (await client.put("/owner/links")).json()
    assert [link["channel"] for link in links] == ["facebook", "whatsapp", "qr"]
    assert [link["code"] for link in (await client.put("/owner/links")).json()] == [
        link["code"] for link in links
    ]
    facebook = links[0]
    assert facebook["page_url"].endswith(f"/b/{business['slug']}?c={facebook['code']}")
    owner = dict(client.cookies)

    client.cookies.clear()
    phone = {"user-agent": "Mozilla/5.0 (Linux; Android 14)"}
    for kind in ("view", "whatsapp", "book"):
        body = {"type": kind, "code": facebook["code"]}
        clicked = await client.post(
            f"/businesses/{business['slug']}/clicks", json=body, headers=phone
        )
        assert clicked.json()["campaign_code"] == facebook["code"]
    client.cookies.clear()
    client.cookies.update(owner)
    # The customer wrote on WhatsApp, and the owner adds them with the reference in the message.
    lead = {"name": "Thandi", "phone": "0821112222", "source": "whatsapp", "code": facebook["code"]}
    assert (await client.post("/owner/leads", json=lead)).json()["source"] == "facebook"

    counted = ("views", "whatsapp_taps", "booking_opens", "leads", "bookings")
    seen = (await client.put("/owner/links")).json()
    assert [seen[0][key] for key in counted] == [1, 1, 1, 1, 0]
    assert [seen[1][key] for key in counted] == [0, 0, 0, 0, 0]
    results = (await client.get("/owner/results")).json()
    assert [results[key] for key in counted] == [1, 1, 1, 1, 0]
    assert {c["name"] for c in results["campaigns"]} >= {"Your Facebook page"}

    # They are not ads: nobody has to approve, plan or pay for them.
    assert (await client.get("/owner/campaigns")).json() == []
    await log_in(client, "admin@demo.example")
    listed = await client.get("/admin/campaigns", params={"business_id": business["id"]})
    assert listed.json()["total"] == 0
    assert all(
        i["business_name"] != business["name"] for i in (await client.get("/admin/calendar")).json()
    )


async def test_qr_code_is_for_the_owner(client: AsyncClient) -> None:
    await live_business(client)
    assert (await client.get("/owner/links/qr.svg")).status_code == 404
    await client.put("/owner/links")
    code = await client.get("/owner/links/qr.svg")
    assert code.headers["content-type"].startswith("image/svg+xml")
    assert code.content.startswith(b"<?xml")
    client.cookies.clear()
    assert (await client.get("/owner/links/qr.svg")).status_code == 401
    await register_owner(client)
    await client.put("/owner/business", json=profile())
    assert (await client.put("/owner/links")).status_code == 409  # not live yet


async def test_demo_business(
    client: AsyncClient, db: AsyncSession, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Ivan's own pictures are private and not in the repository: use stand-ins.
    for name in ["logo.webp", "flyer.jpg", *(s[-1] for s in demo.SERVICES if s[-1])]:
        (tmp_path / name).write_bytes(picture((600, 400)))
    monkeypatch.setattr(demo, "PICTURES", tmp_path)
    business = await demo.add(db, DEMO_PASSWORD, "0821234567")
    again = await demo.add(db, DEMO_PASSWORD, "0820000000")
    assert again.id == business.id
    page = (await client.get(f"/businesses/{business.slug}")).json()
    assert page["whatsapp_phone"] == "+27821234567"
    assert [t["slug"] for t in page["trades"]] == ["aircon-refrigeration", "general-maintenance"]
    assert [bool(s["photo"]) for s in page["services"]] == [True] * 4 + [False] * 3
    assert page["logo"] and page["flyer"] and page["photos"] == [] and page["rating"] is None

    robotless = {"user-agent": "Mozilla/5.0 (Linux; Android 14)"}
    await client.post(
        f"/businesses/{business.slug}/clicks", json={"type": "view"}, headers=robotless
    )
    await demo.clear(db)
    for table in (Booking, Lead, ClickEvent):
        left = await db.scalar(
            select(func.count()).select_from(table).where(table.business_id == business.id)
        )
        assert left == 0


async def test_demo_never_runs_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "environment", "production")
    monkeypatch.setenv("SEED_DEMO_PASSWORD", "x")
    monkeypatch.setenv("DEMO_WHATSAPP", "0821234567")
    with pytest.raises(SystemExit):
        await demo.main(clearing=True)

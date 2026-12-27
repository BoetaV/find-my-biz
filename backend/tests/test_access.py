import pytest
from httpx import AsyncClient

from tests.conftest import as_input, live_business, log_in, profile, register_owner
from tests.test_photos import image_bytes


async def test_owner_sees_only_their_own_business(client: AsyncClient) -> None:
    await log_in(client, "owner1@demo.example")
    first = (await client.get("/owner/business")).json()
    # A business id supplied by the caller must make no difference.
    await log_in(client, "owner2@demo.example")
    second = (await client.get("/owner/business", params={"business_id": first["id"]})).json()
    assert first["slug"] == "demo-algoa-plumbing"
    assert second["slug"] == "demo-kariega-electrical"


@pytest.mark.parametrize(
    ("email", "path", "expected"),
    [
        (None, "/owner/business", 401),
        (None, "/admin/businesses", 401),
        ("owner1@demo.example", "/admin/businesses", 403),
        ("admin@demo.example", "/owner/business", 403),
        ("admin@demo.example", "/admin/businesses", 200),
    ],
)
async def test_roles(client: AsyncClient, email: str | None, path: str, expected: int) -> None:
    if email:
        await log_in(client, email)
    assert (await client.get(path)).status_code == expected


async def test_demo_businesses_are_marked(client: AsyncClient) -> None:
    await log_in(client, "admin@demo.example")
    rows = (await client.get("/admin/businesses", params={"limit": 100})).json()["items"]
    demos = [row for row in rows if row["name"].startswith("Demo")]
    assert len(demos) == 3
    assert all(row["is_demo"] for row in demos)


async def test_owner_cannot_use_admin_actions(client: AsyncClient) -> None:
    mine = await live_business(client)
    status = f"/admin/businesses/{mine['id']}/status"
    assert (await client.post(status, json={"status": "active"})).status_code == 403
    assert (await client.get(f"/admin/businesses/{mine['id']}")).status_code == 403


async def test_owner_cannot_change_another_business(client: AsyncClient) -> None:
    first = await live_business(client)
    photo = (await client.post("/owner/photos", content=image_bytes())).json()
    first_cookies = dict(client.cookies)

    await register_owner(client)
    service = {**as_input(first["services"][0]), "name": "Taken over"}
    second = (await client.put("/owner/business", json=profile(services=[service]))).json()
    assert second["id"] != first["id"]
    assert second["services"][0]["id"] != first["services"][0]["id"]
    assert (await client.delete(f"/owner/photos/{photo['id']}")).status_code == 404

    client.cookies.clear()
    client.cookies.update(first_cookies)
    after = (await client.get("/owner/business")).json()
    assert after["services"][0]["name"] == "Fix a leak"
    assert [p["id"] for p in after["photos"]] == [photo["id"]]

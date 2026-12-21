import pytest
from httpx import AsyncClient

from tests.conftest import log_in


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
    rows = (await client.get("/admin/businesses")).json()
    assert len(rows) == 3
    assert all(row["is_demo"] and row["name"].startswith("Demo") for row in rows)

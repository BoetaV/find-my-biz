from typing import Any

from httpx import AsyncClient

from tests.conftest import live_business


async def search(client: AsyncClient, trade: str, place: str) -> dict[str, Any]:
    response = await client.get("/search", params={"trade": trade, "place": place, "limit": 50})
    assert response.status_code == 200
    result: dict[str, Any] = response.json()
    return result


async def test_towns_and_suburbs_match_each_other(client: AsyncClient) -> None:
    town = await live_business(client, trades=["locksmiths"], areas=["gqeberha"])
    suburb = await live_business(client, trades=["locksmiths"], areas=["gqeberha-walmer"])

    async def slugs(place: str) -> set[str]:
        return {b["slug"] for b in (await search(client, "locksmiths", place))["businesses"]}

    assert await slugs("gqeberha") == {town["slug"], suburb["slug"]}
    assert await slugs("gqeberha-walmer") == {town["slug"], suburb["slug"]}
    assert await slugs("gqeberha-lorraine") == {town["slug"]}
    assert await slugs("kariega") == set()


async def test_empty_result_suggests_the_nearest_town(client: AsyncClient) -> None:
    await live_business(client, trades=["glaziers"], areas=["mthatha"])
    await live_business(client, trades=["glaziers"], areas=["kariega"])
    empty = await search(client, "glaziers", "despatch")
    assert (empty["total"], empty["indexable"]) == (0, False)
    assert [p["slug"] for p in empty["nearby"]] == ["kariega", "mthatha"]


async def test_demo_pages_are_not_indexed(client: AsyncClient) -> None:
    demo = await search(client, "electricians", "kariega")
    assert demo["total"] == 1
    assert demo["indexable"] is False
    listed = (await client.get("/sitemap")).json()
    assert not [b for b in listed["businesses"] if b["slug"].startswith("demo-")]


async def test_real_pages_are_indexed_once_per_town(client: AsyncClient) -> None:
    areas = ["gqeberha-walmer", "gqeberha-lorraine"]
    await live_business(client, trades=["welders"], areas=areas)
    assert (await search(client, "welders", "gqeberha"))["indexable"] is True
    assert (await search(client, "welders", "gqeberha-walmer"))["indexable"] is False
    pages = (await client.get("/sitemap")).json()["pages"]
    assert [p for p in pages if p["trade"] == "welders"] == [
        {"trade": "welders", "place": "gqeberha"}
    ]


async def test_card_shows_the_lowest_price(client: AsyncClient) -> None:
    services = [
        {"name": "Big job", "price_type": "quote"},
        {"name": "Call-out", "price_type": "fixed", "price_cents": 60000},
        {"name": "Small job", "price_type": "from", "price_cents": 35000},
    ]
    await live_business(client, trades=["tutors"], areas=["komani"], services=services)
    result = await search(client, "tutors", "komani")
    assert result["businesses"][0]["from_price_cents"] == 35000


async def test_unknown_trade_or_place_is_404(client: AsyncClient) -> None:
    for trade, place in (("wizards", "gqeberha"), ("plumbers", "atlantis")):
        params = {"trade": trade, "place": place}
        assert (await client.get("/search", params=params)).status_code == 404


async def test_place_list_has_towns_first(client: AsyncClient) -> None:
    kinds = [p["kind"] for p in (await client.get("/places/all")).json()]
    assert kinds == sorted(kinds, reverse=True)

import pytest
from alembic.config import Config
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from alembic import command
from app.core.phone import normalise_phone
from app.models import Place, Trade
from app.seed import seed_places, seed_trades


async def test_health(client: AsyncClient) -> None:
    assert (await client.get("/health")).json() == {"status": "ok"}


async def test_trades_are_grouped(client: AsyncClient) -> None:
    categories = (await client.get("/trades")).json()
    assert len(categories) == 6
    first = categories[0]["trades"][0]
    assert (first["slug"], first["name"]) == ("plumbers", "Plumbers")
    assert first["services"][0]["name"] == "Unblock toilet or drain"


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Gqeberha", "Gqeberha"),
        ("port eliz", "Gqeberha"),
        ("PE", "Gqeberha"),
        ("Uitenhage", "Kariega"),
        ("grahamstown", "Makhanda"),
        ("East London", "KuGompo City"),
        ("Graaff-Reinet", "Robert Sobukwe Town"),
        ("gqebera", "Gqeberha"),
        ("Walmer", "Walmer"),
    ],
)
async def test_old_new_and_misspelt_names(client: AsyncClient, query: str, expected: str) -> None:
    results = (await client.get("/places", params={"q": query})).json()
    assert results[0]["name"] == expected


async def test_wildcards_are_literal(client: AsyncClient) -> None:
    assert (await client.get("/places", params={"q": "%%"})).json() == []


async def test_seeding_twice_adds_nothing(db: AsyncSession) -> None:
    async def counts() -> tuple[int | None, int | None]:
        return (
            await db.scalar(select(func.count()).select_from(Place)),
            await db.scalar(select(func.count()).select_from(Trade)),
        )

    before = await counts()
    await seed_trades(db)
    await seed_places(db)
    assert await counts() == before


@pytest.mark.parametrize("raw", ["082 123 4567", "+27 82 123 4567", "0821234567", "27821234567"])
def test_phone_becomes_e164(raw: str) -> None:
    assert normalise_phone(raw) == "+27821234567"


@pytest.mark.parametrize("raw", ["", "123", "not a phone", "082 123 456"])
def test_bad_phone_is_rejected(raw: str) -> None:
    with pytest.raises(ValueError, match="valid phone"):
        normalise_phone(raw)


def test_models_match_migrations(migrated: None) -> None:
    command.check(Config("alembic.ini"))

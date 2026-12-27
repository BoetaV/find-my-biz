import asyncio
import os
import tempfile
import uuid
from collections.abc import AsyncIterator, Iterator
from typing import Any

# Tests use their own database, never the development one. Set before the app is imported.
_base = os.environ.get(
    "TEST_DATABASE_SERVER", "postgresql+asyncpg://khangela:khangela@localhost:5460"
)
# Give each run its own TEST_DATABASE_NAME to run parts of the suite side by side.
_name = os.environ.get("TEST_DATABASE_NAME", "khangela_test")
assert _name.startswith("khangela_test") and _name.replace("_", "").isalnum()
os.environ["DATABASE_URL"] = f"{_base}/{_name}"
os.environ["ENVIRONMENT"] = "test"
os.environ["EMAIL_OUTBOX_DIR"] = tempfile.mkdtemp(prefix="khangela-outbox-")
os.environ["MEDIA_DIR"] = tempfile.mkdtemp(prefix="khangela-test-")

import pytest
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import NullPool, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from alembic import command
from app.core.db import get_engine, get_sessionmaker
from app.main import app
from app.seed import seed_demo, seed_places, seed_trades

DEMO_PASSWORD = "demo-password-1"


async def _recreate_database() -> None:
    engine = create_async_engine(
        f"{_base}/postgres", isolation_level="AUTOCOMMIT", poolclass=NullPool
    )
    async with engine.connect() as connection:
        await connection.execute(text(f"DROP DATABASE IF EXISTS {_name} WITH (FORCE)"))
        await connection.execute(text(f"CREATE DATABASE {_name}"))
    await engine.dispose()


@pytest.fixture(scope="session")
def migrated() -> Iterator[None]:
    asyncio.run(_recreate_database())
    command.upgrade(Config("alembic.ini"), "head")
    yield


@pytest.fixture(scope="session")
async def seeded(migrated: None) -> AsyncIterator[None]:
    async with get_sessionmaker()() as session:
        await seed_trades(session)
        await seed_places(session)
        await seed_demo(session, DEMO_PASSWORD)
        await session.commit()
    yield
    await get_engine().dispose()


@pytest.fixture
async def db(seeded: None) -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as session:
        await session.execute(text("DELETE FROM rate_limits"))
        await session.commit()
        yield session


@pytest.fixture
async def client(db: AsyncSession) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test/api/v1") as http:
        yield http


async def log_in(client: AsyncClient, email: str) -> None:
    response = await client.post("/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert response.status_code == 200, response.text


async def register_owner(client: AsyncClient) -> None:
    client.cookies.clear()
    body = {
        "name": "Test Owner",
        "email": f"{uuid.uuid4().hex}@example.com",
        "phone": "0821234567",
        "password": "a-long-password",
    }
    response = await client.post("/auth/register", json=body)
    assert response.status_code == 201, response.text


def profile(**changes: Any) -> dict[str, Any]:
    return {
        "name": f"Test Business {uuid.uuid4().hex[:8]}",
        "description": "Geyser repairs",
        "whatsapp_phone": "082 123 4567",
        "trade": "plumbers",
        "areas": ["jeffreys-bay"],
        "services": [{"name": "Fix a leak", "price_type": "from", "price_cents": 45050}],
        "hours": [{"weekday": 0, "opens": "08:00", "closes": "17:00"}],
        "registrations": [],
        **changes,
    }


async def live_business(client: AsyncClient, **changes: Any) -> dict[str, Any]:
    """Sign up, fill in, submit and approve. Leaves the client logged in as the owner."""
    await register_owner(client)
    owner_cookies = dict(client.cookies)
    saved = await client.put("/owner/business", json=profile(**changes))
    assert saved.status_code == 200, saved.text
    assert (await client.post("/owner/business/submit")).status_code == 200
    await log_in(client, "admin@demo.example")
    approved = await client.post(
        f"/admin/businesses/{saved.json()['id']}/status", json={"status": "active"}
    )
    assert approved.status_code == 200, approved.text
    client.cookies.clear()
    client.cookies.update(owner_cookies)
    result: dict[str, Any] = saved.json()
    return result


def as_input(service: dict[str, Any]) -> dict[str, Any]:
    """A service as the API gave it, ready to send back. Pictures are sent on their own."""
    return {key: value for key, value in service.items() if key != "photo"}

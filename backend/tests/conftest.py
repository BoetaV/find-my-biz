import asyncio
import os
from collections.abc import AsyncIterator, Iterator

# Tests use their own database, never the development one. Set before the app is imported.
_base = os.environ.get(
    "TEST_DATABASE_SERVER", "postgresql+asyncpg://khangela:khangela@localhost:5460"
)
os.environ["DATABASE_URL"] = f"{_base}/khangela_test"
os.environ["ENVIRONMENT"] = "test"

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
        await connection.execute(text("DROP DATABASE IF EXISTS khangela_test WITH (FORCE)"))
        await connection.execute(text("CREATE DATABASE khangela_test"))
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

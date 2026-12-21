import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User, UserSession
from tests.conftest import log_in


def new_owner(**changes: str) -> dict[str, str]:
    return {
        "name": "Thandi Test",
        "email": f"{uuid.uuid4().hex}@Example.com",
        "phone": "082 123 4567",
        "password": "a-long-password",
        **changes,
    }


async def test_register_logs_in_and_normalises(client: AsyncClient) -> None:
    body = new_owner()
    response = await client.post("/auth/register", json=body)
    assert response.status_code == 201
    me = (await client.get("/auth/me")).json()
    assert (me["phone"], me["role"]) == ("+27821234567", "owner")
    assert me["email"] == body["email"].lower()
    assert "password" not in response.text
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie


async def test_cannot_register_as_admin(client: AsyncClient) -> None:
    response = await client.post("/auth/register", json=new_owner(role="admin"))
    assert response.status_code == 422


async def test_duplicate_email_ignores_case(client: AsyncClient) -> None:
    body = new_owner()
    await client.post("/auth/register", json=body)
    response = await client.post("/auth/register", json={**body, "email": body["email"].upper()})
    assert response.status_code == 409


async def test_validation_errors_do_not_echo_the_password(client: AsyncClient) -> None:
    response = await client.post("/auth/register", json=new_owner(password="hunter2"))
    assert response.status_code == 422
    assert "hunter2" not in response.text


async def test_wrong_password_and_unknown_email_look_the_same(client: AsyncClient) -> None:
    wrong = {"password": "not-the-password"}
    known = await client.post("/auth/login", json={"email": "owner1@demo.example", **wrong})
    unknown = await client.post("/auth/login", json={"email": "nobody@demo.example", **wrong})
    assert known.status_code == unknown.status_code == 401
    assert known.json() == unknown.json()


async def test_login_is_rate_limited_per_account(client: AsyncClient) -> None:
    body = {"email": "owner2@demo.example", "password": "not-the-password"}
    codes = [(await client.post("/auth/login", json=body)).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


async def test_successful_logins_do_not_count(client: AsyncClient) -> None:
    for _ in range(7):
        await log_in(client, "owner2@demo.example")


async def test_logout_ends_the_session_on_the_server(client: AsyncClient) -> None:
    await log_in(client, "owner1@demo.example")
    token = client.cookies["session"]
    assert (await client.post("/auth/logout")).status_code == 204
    response = await client.get("/auth/me", headers={"cookie": f"session={token}"})
    assert response.status_code == 401


async def test_expired_session_is_refused(client: AsyncClient, db: AsyncSession) -> None:
    await log_in(client, "owner1@demo.example")
    await db.execute(update(UserSession).values(expires_at=datetime.now(UTC) - timedelta(days=1)))
    await db.commit()
    assert (await client.get("/auth/me")).status_code == 401


async def test_deactivated_user_loses_access(client: AsyncClient, db: AsyncSession) -> None:
    body = new_owner()
    await client.post("/auth/register", json=body)
    user = await db.scalar(select(User).where(User.email == body["email"].lower()))
    assert user is not None
    user.is_active = False
    await db.commit()
    assert (await client.get("/auth/me")).status_code == 401


@pytest.mark.parametrize(
    ("origin", "expected"), [("https://evil.example", 403), ("http://localhost:3100", 204)]
)
async def test_cross_site_writes_are_blocked(
    client: AsyncClient, origin: str, expected: int
) -> None:
    response = await client.post("/auth/logout", headers={"origin": origin})
    assert response.status_code == expected

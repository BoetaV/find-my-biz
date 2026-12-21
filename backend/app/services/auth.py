import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import hash_password, hash_token, new_token, verify_password
from app.models import AuditLog, Role, User, UserSession
from app.schemas.auth import RegisterIn


class EmailTakenError(Exception):
    pass


async def create_user(db: AsyncSession, data: RegisterIn, role: Role) -> User:
    user = User(
        name=data.name,
        email=data.email,
        phone=data.phone,
        role=role,
        password_hash=await asyncio.to_thread(hash_password, data.password),
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise EmailTakenError from exc
    db.add(
        AuditLog(
            actor_id=user.id,
            action="user.created",
            entity_type="user",
            entity_id=str(user.id),
            detail={"role": role.value},
        )
    )
    await db.commit()
    return user


async def authenticate(db: AsyncSession, email: str, password: str) -> User | None:
    user = await db.scalar(select(User).where(User.email == email))
    valid = await asyncio.to_thread(verify_password, password, user.password_hash if user else None)
    return user if user and valid and user.is_active else None


async def start_session(db: AsyncSession, user: User) -> str:
    now = datetime.now(UTC)
    await db.execute(
        delete(UserSession).where(UserSession.user_id == user.id, UserSession.expires_at < now)
    )
    token = new_token()
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=now + timedelta(days=get_settings().session_days),
        )
    )
    await db.commit()
    return token


async def user_for_token(db: AsyncSession, token: str) -> User | None:
    session = await db.scalar(
        select(UserSession).where(
            UserSession.token_hash == hash_token(token), UserSession.expires_at > datetime.now(UTC)
        )
    )
    return session.user if session and session.user.is_active else None


async def end_session(db: AsyncSession, token: str) -> None:
    await db.execute(delete(UserSession).where(UserSession.token_hash == hash_token(token)))
    await db.commit()

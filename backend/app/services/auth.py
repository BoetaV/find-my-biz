import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import hash_password, hash_token, new_token, verify_password
from app.models import AuditLog, Job, PasswordReset, Role, User, UserSession
from app.schemas.auth import RegisterIn

RESET_LASTS = timedelta(hours=1)


class EmailTakenError(Exception):
    pass


class ResetLinkError(Exception):
    """The link is wrong, used, replaced by a newer one, or too old."""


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


async def ask_reset(db: AsyncSession, email: str) -> None:
    """Queue the email with the link. Says nothing about whether the account exists."""
    user = await db.scalar(select(User).where(User.email == email, User.is_active))
    if user:
        db.add(Job(kind="password_reset", user_id=user.id))
        await db.commit()


async def new_reset_token(db: AsyncSession, user: User) -> str:
    """Made while the email is being sent, so the link itself is never stored. The old one stops."""
    token = new_token()
    await db.merge(
        PasswordReset(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + RESET_LASTS,
        )
    )
    return token


async def reset_password(db: AsyncSession, token: str, password: str) -> User:
    password_hash = await asyncio.to_thread(hash_password, password)
    # Deleting it first means that the same link can never be used twice, not even at once.
    user_id = await db.scalar(
        delete(PasswordReset)
        .where(
            PasswordReset.token_hash == hash_token(token),
            PasswordReset.expires_at > datetime.now(UTC),
        )
        .returning(PasswordReset.user_id)
    )
    user = await db.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        await db.rollback()
        raise ResetLinkError
    user.password_hash = password_hash
    await db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    db.add(Job(kind="password_changed", user_id=user.id))
    db.add(
        AuditLog(
            actor_id=user.id,
            action="user.password_reset",
            entity_type="user",
            entity_id=str(user.id),
            detail={},
        )
    )
    await db.commit()
    return user

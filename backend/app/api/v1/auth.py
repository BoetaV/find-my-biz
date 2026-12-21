from fastapi import APIRouter, HTTPException, Request, Response, status

from app.api.deps import CurrentUser
from app.core.config import get_settings
from app.core.db import Db
from app.models import Role, User
from app.schemas.auth import LoginIn, RegisterIn, UserOut
from app.services import auth, rate_limit

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def _log_in(response: Response, db: Db, user: User) -> None:
    settings = get_settings()
    response.set_cookie(
        settings.cookie_name,
        await auth.start_session(db, user),
        max_age=settings.session_days * 86400,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path="/",
    )


@router.post("/register", status_code=status.HTTP_201_CREATED, operation_id="register")
async def register(data: RegisterIn, request: Request, response: Response, db: Db) -> UserOut:
    await rate_limit.hit(
        db, "register-ip", _client_ip(request), get_settings().register_attempts_per_ip
    )
    try:
        user = await auth.create_user(db, data, Role.owner)
    except auth.EmailTakenError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "That email already has an account. Log in instead."
        ) from exc
    await _log_in(response, db, user)
    return UserOut.model_validate(user)


@router.post("/login", operation_id="login")
async def login(data: LoginIn, request: Request, response: Response, db: Db) -> UserOut:
    settings = get_settings()
    await rate_limit.hit(db, "login-ip", _client_ip(request), settings.login_attempts_per_ip)
    await rate_limit.hit(db, "login-account", data.email, settings.login_attempts_per_account)
    user = await auth.authenticate(db, data.email, data.password)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is incorrect")
    # Only failed attempts count, so people who log in often are not locked out.
    await rate_limit.clear(db, "login-account", data.email)
    await _log_in(response, db, user)
    return UserOut.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, operation_id="logout")
async def logout(request: Request, response: Response, db: Db) -> None:
    settings = get_settings()
    if token := request.cookies.get(settings.cookie_name):
        await auth.end_session(db, token)
    response.delete_cookie(
        settings.cookie_name,
        path="/",
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
    )


@router.get("/me", operation_id="getMe")
async def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)

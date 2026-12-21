from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from app.core.config import get_settings
from app.core.db import Db
from app.models import Business, Role, User
from app.services import auth, businesses


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def current_user(request: Request, db: Db) -> User:
    token = request.cookies.get(get_settings().cookie_name)
    user = await auth.user_for_token(db, token) if token else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please log in")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_role(role: Role) -> Callable[[User], Awaitable[User]]:
    async def check(user: CurrentUser) -> User:
        if user.role != role:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have access to this")
        return user

    return check


Owner = Annotated[User, Depends(require_role(Role.owner))]
Admin = Annotated[User, Depends(require_role(Role.admin))]


async def own_business(owner: Owner, db: Db) -> Business:
    """The only way owner routes get a business: from the session, never from the request."""
    business = await businesses.for_owner(db, owner.id)
    if business is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You have not added a business yet")
    return business


OwnBusiness = Annotated[Business, Depends(own_business)]

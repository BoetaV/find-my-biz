"""Create an admin account: python -m app.create_admin. Admins cannot sign up over the web."""

import asyncio
import getpass

from app.core.db import get_engine, get_sessionmaker
from app.models import Role
from app.schemas.auth import RegisterIn
from app.services.auth import create_user


async def create(data: RegisterIn) -> None:
    async with get_sessionmaker()() as db:
        await create_user(db, data, Role.admin)
    await get_engine().dispose()


if __name__ == "__main__":
    details = RegisterIn(
        name=input("Name: "),
        email=input("Email: "),
        phone=input("Phone: "),
        password=getpass.getpass("Password (10 or more characters): "),
    )
    asyncio.run(create(details))
    print("Admin created")

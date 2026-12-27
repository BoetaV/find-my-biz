"""Put the businesses we want to invite on the private list that only admins see.

python -m app.add_prospects

It reads backend/private/prospects.json, which is never committed. It adds what is missing and
never changes what is already there, so it is safe to run again. Nothing becomes public: a business
gets a page only when its owner signs up and an admin approves it.
"""

import asyncio
import sys
from pathlib import Path

from pydantic import TypeAdapter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_engine, get_sessionmaker
from app.models import Prospect, Role, User
from app.schemas.prospect import ProspectIn
from app.services import prospects

FILE = Path(__file__).resolve().parent.parent / "private" / "prospects.json"


async def add(db: AsyncSession, admin: User, rows: list[ProspectIn]) -> tuple[int, int]:
    """How many were added, and how many were already on the list."""
    added = 0
    for row in rows:
        if await db.scalar(select(Prospect.id).where(Prospect.phone == row.phone)):
            continue
        await prospects.save(db, admin, row)
        added += 1
    return added, len(rows) - added


async def main() -> None:
    if not FILE.exists():
        sys.exit("There is no backend/private/prospects.json")
    rows = TypeAdapter(list[ProspectIn]).validate_json(FILE.read_bytes())
    async with get_sessionmaker()() as db:
        admin = await db.scalar(
            select(User).where(User.role == Role.admin).order_by(User.created_at).limit(1)
        )
        if admin is None:
            sys.exit("Create an admin first: make admin")
        added, known = await add(db, admin, rows)
    await get_engine().dispose()
    print(f"Added {added} businesses to the private list. {known} were already on it")


if __name__ == "__main__":
    asyncio.run(main())

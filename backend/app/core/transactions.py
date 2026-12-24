from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from psycopg.errors import UniqueViolation
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import Base
from app.core.errors import DomainError


async def add_first(session: AsyncSession, *rows: Base) -> None:
    """Saves rows that later ones point at: without relationships, the ORM may insert them late."""
    session.add_all(rows)
    await session.flush()


@asynccontextmanager
async def begin_unique(session: AsyncSession, on_duplicate: DomainError) -> AsyncIterator[None]:
    """A transaction where the database's own unique rules decide which of two writers wins."""
    try:
        async with session.begin():
            yield
    except IntegrityError as error:
        if isinstance(error.orig, UniqueViolation):
            raise on_duplicate from error
        raise

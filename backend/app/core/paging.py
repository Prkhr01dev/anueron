from collections.abc import Sequence
from dataclasses import dataclass
from typing import Annotated, Any
from uuid import UUID

from fastapi import Query
from sqlalchemy import Row, Select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.core.schemas import Schema

# Selected columns by name. Pydantic checks their types on the way out.
AnyRow = Row[*tuple[Any, ...]]


class PageRequest(Schema):
    """Newest first. IDs are time-ordered, so the last ID seen marks where to continue."""

    limit: Annotated[int, Query(ge=1, le=100)] = 50
    before: UUID | None = None


PageQuery = Annotated[PageRequest, Query()]


class Page[T](Schema):
    items: list[T]
    next_before: UUID | None


@dataclass(frozen=True)
class Slice[T]:
    """What a service returns; the route's `Page` model decides which columns leave the server."""

    items: Sequence[T]
    next_before: UUID | None


async def paginate(
    session: AsyncSession,
    statement: Select[*tuple[Any, ...]],
    id_column: InstrumentedAttribute[UUID],
    page: PageRequest,
) -> Slice[AnyRow]:
    """`statement` selects named columns, one of them `id`."""
    if page.before:
        statement = statement.where(id_column < page.before)
    return await newest(session, statement, id_column, page.limit)


async def newest(
    session: AsyncSession,
    statement: Select[*tuple[Any, ...]],
    id_column: InstrumentedAttribute[UUID],
    limit: int,
) -> Slice[AnyRow]:
    statement = statement.order_by(id_column.desc()).limit(limit + 1)
    rows = (await session.execute(statement)).all()
    items = rows[:limit]
    return Slice(items, items[-1].id if len(rows) > limit else None)

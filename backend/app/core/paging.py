from collections.abc import Sequence
from dataclasses import dataclass
from typing import Annotated, Any
from uuid import UUID

from fastapi import Query
from sqlalchemy import Row, Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.core.schemas import Schema

# Selected columns by name. Pydantic checks their types on the way out.
AnyRow = Row[*tuple[Any, ...]]


class PageRequest(Schema):
    """Newest first, unless the endpoint says otherwise.

    IDs are time-ordered, so the last ID seen marks where to continue.
    """

    limit: Annotated[int, Query(ge=1, le=100)] = 50
    before: UUID | None = None


PageQuery = Annotated[PageRequest, Query()]


class Page[T](Schema):
    items: list[T]
    next_before: UUID | None


class CountedPage[T](Page[T]):
    total: int
    """In the whole list, not on this page."""


@dataclass(frozen=True)
class Slice[T]:
    """What a service returns; the route's `Page` model decides which columns leave the server."""

    items: Sequence[T]
    next_before: UUID | None


@dataclass(frozen=True)
class CountedSlice[T](Slice[T]):
    """Only for short lists: every row of the list is counted for each page."""

    total: int


async def paginate_counted(
    session: AsyncSession,
    statement: Select[*tuple[Any, ...]],
    id_column: InstrumentedAttribute[UUID],
    page: PageRequest,
) -> CountedSlice[AnyRow]:
    total = await session.scalar(select(func.count()).select_from(statement.subquery()))
    rows = await paginate(session, statement, id_column, page)
    return CountedSlice(rows.items, rows.next_before, total or 0)


async def paginate(
    session: AsyncSession,
    statement: Select[*tuple[Any, ...]],
    id_column: InstrumentedAttribute[UUID],
    page: PageRequest,
    *,
    oldest_first: bool = False,
) -> Slice[AnyRow]:
    """`statement` selects named columns, one of them `id`."""
    if page.before:
        last = page.before
        statement = statement.where(id_column > last if oldest_first else id_column < last)
    order = id_column.asc() if oldest_first else id_column.desc()
    return await _first(session, statement.order_by(order), page.limit)


async def newest(
    session: AsyncSession,
    statement: Select[*tuple[Any, ...]],
    id_column: InstrumentedAttribute[UUID],
    limit: int,
) -> Slice[AnyRow]:
    return await _first(session, statement.order_by(id_column.desc()), limit)


async def _first(
    session: AsyncSession, statement: Select[*tuple[Any, ...]], limit: int
) -> Slice[AnyRow]:
    rows = (await session.execute(statement.limit(limit + 1))).all()
    items = rows[:limit]
    return Slice(items, items[-1].id if len(rows) > limit else None)

"""Which business the code is working for (SECURITY section 5).

Every table with business data has a row-level security policy, and every transaction runs as a
role that cannot step around it. So a query names no business: it sees one, or it fails.
"""

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, event, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, Session, SessionTransaction

# Created by migration 0007, without a login. The database's own user may bypass every policy.
APP_ROLE = "anueron_app"
LOOKUP_ROLE = "anueron_lookup"
OPERATOR_ROLE = "anueron_operator"

_business: ContextVar[UUID | None] = ContextVar("business", default=None)
_ENTER = text("SELECT set_config('role', :role, true), set_config('app.business_id', :id, true)")
_SWITCH = text("SELECT set_config('role', :role, true)")


@contextmanager
def acting_for(business_id: UUID) -> Iterator[None]:
    """Every transaction that starts inside belongs to this business, in any session."""
    token = _business.set(business_id)
    try:
        yield
    finally:
        _business.reset(token)


def business_in_force() -> UUID | None:
    """For a limit in memory. Queries never need it."""
    return _business.get()


class BusinessSession(Session):
    """The only kind of session the app opens."""


@event.listens_for(BusinessSession, "after_begin")
def _enter_business(_: Session, __: SessionTransaction, connection: Connection) -> None:
    """Both settings end with the transaction. An empty ID is no UUID, so it fails every query."""
    connection.execute(_ENTER, {"role": APP_ROLE, "id": str(_business.get() or "")})


@asynccontextmanager
async def across_businesses(session: AsyncSession) -> AsyncIterator[None]:
    """For finding whose something is, and for adding up what everyone spent. Nothing else.

    The role can read a few columns, such as token hashes and costs, and change nothing. Migration
    0007 lists them.
    """
    async with _as_role(session, LOOKUP_ROLE):
        yield


@asynccontextmanager
async def as_operator(session: AsyncSession) -> AsyncIterator[None]:
    """For the command line only: lists businesses and decides which may reach people."""
    async with _as_role(session, OPERATOR_ROLE):
        yield


@asynccontextmanager
async def _as_role(session: AsyncSession, role: str) -> AsyncIterator[None]:
    await session.flush()
    await session.execute(_SWITCH, {"role": role})
    yield
    # Skipped after an error: the narrower role then stays until the transaction ends.
    await session.execute(_SWITCH, {"role": APP_ROLE})


async def lock_for_business(session: AsyncSession, name: str) -> None:
    """One holder at a time within a business. Others are not kept waiting."""
    key = func.concat(name, ":", func.current_setting("app.business_id"))
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(key, 0))))


async def business_with(
    session: AsyncSession, column: InstrumentedAttribute[Any], value: object
) -> UUID | None:
    """The business of the one row with this value, in a transaction of its own."""
    async with session.begin(), across_businesses(session):
        return await session.scalar(select(column.class_.business_id).where(column == value))

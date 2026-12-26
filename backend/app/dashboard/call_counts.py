"""Counts of calls over a period. Each uses the conditions that the list of calls uses."""

from collections.abc import Sequence
from datetime import date as Day
from typing import Any

from sqlalchemy import ColumnElement, Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import Proposal
from app.calls import conditions
from app.calls.conditions import OPEN, CallStep, reached
from app.calls.models import Call, Direction
from app.calls.selection import CallOutcome, CallSelection, between, day_of, selected
from app.core.paging import AnyRow


def _attempted(about: CallSelection, first: Day, last: Day) -> list[ColumnElement[bool]]:
    return [
        *between(Call.started_at, first, last),
        *selected(about),
        *selected(CallSelection(outcome=CallOutcome.ATTEMPTED)),
    ]


async def calls_by_day(
    session: AsyncSession, about: CallSelection, first: Day, last: Day
) -> Sequence[AnyRow]:
    statement = (
        select(day_of(Call.started_at).label("day"), Call.state, func.count().label("calls"))
        .where(*_attempted(about, first, last))
        .group_by("day", Call.state)
    )
    return (await session.execute(statement)).all()


async def path(session: AsyncSession, about: CallSelection, first: Day, last: Day) -> AnyRow:
    is_open = select(Proposal.id).where(Proposal.call_id == Call.id, Proposal.status.in_(OPEN))
    waiting = reached(CallStep.REQUEST) & ~reached(CallStep.APPROVED) & is_open.exists()

    def those(condition: ColumnElement[bool]) -> ColumnElement[int]:
        return func.count().filter(condition)

    statement = select(
        func.count().label("calls"),
        those(reached(CallStep.COMPLETED)).label("completed"),
        those(reached(CallStep.REQUEST)).label("with_request"),
        those(reached(CallStep.APPROVED)).label("with_approved_request"),
        those(reached(CallStep.ORDER)).label("with_order"),
        those(waiting).label("waiting"),
    )
    return (await session.execute(statement.where(*_attempted(about, first, last)))).one()


async def open_requests(session: AsyncSession, about: CallSelection, first: Day, last: Day) -> int:
    statement = (
        select(func.count())
        .select_from(Proposal)
        .join(Call, Call.id == Proposal.call_id)
        .where(*_attempted(about, first, last), Proposal.status.in_(OPEN))
    )
    return await session.scalar(statement) or 0


async def incoming_by_hour(
    session: AsyncSession, about: CallSelection, first: Day, last: Day
) -> Sequence[AnyRow]:
    weekday, hour = conditions.weekday.label("weekday"), conditions.hour.label("hour")
    statement = (
        select(weekday, hour, func.count().label("calls"))
        .where(*_attempted(about, first, last), Call.direction == Direction.INBOUND)
        .group_by(weekday, hour)
        .order_by(weekday, hour)
    )
    return (await session.execute(statement)).all()


async def talk(session: AsyncSession, about: CallSelection, first: Day, last: Day) -> AnyRow:
    statement: Select[*tuple[Any, ...]] = select(
        func.count().label("calls"),
        func.coalesce(func.sum(Call.recording_ms), 0).label("total_ms"),
        func.percentile_cont(0.5).within_group(Call.recording_ms).label("median_ms"),
    ).where(*_attempted(about, first, last), Call.recording_ms.is_not(None))
    return (await session.execute(statement)).one()

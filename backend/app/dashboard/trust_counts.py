"""What still needs a person, how reliable the answers were, and what it all cost."""

from collections.abc import Sequence
from datetime import date as Day

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import Approval, Proposal
from app.actions.repository import has_message_problem, was_changed
from app.calls.conditions import OPEN, CallNeed, needs, value_waits
from app.calls.models import Call, CallState
from app.calls.selection import CallSelection, between, selected
from app.core.db import JsonObject
from app.core.paging import AnyRow
from app.evidence.models import FieldValue
from app.sarvam.models import UsageEvent


async def waiting_requests(session: AsyncSession) -> AnyRow:
    statement = select(
        func.count().label("count"), func.min(Proposal.created_at).label("oldest_at")
    )
    return (await session.execute(statement.where(Proposal.status.in_(OPEN)))).one()


async def calls_with_unclear_value(session: AsyncSession) -> int:
    """Starts from the few unclear values, as the daily summary does, and not from every call."""
    calls = func.count(FieldValue.call_id.distinct())
    statement = select(calls).join(Call, Call.id == FieldValue.call_id).where(value_waits())
    return await session.scalar(statement) or 0


async def unread_calls(session: AsyncSession) -> int:
    unread = select(func.count()).select_from(Call).where(needs(CallNeed.READING))
    return await session.scalar(unread) or 0


async def unknown_calls(session: AsyncSession) -> int:
    unknown = select(func.count()).select_from(Call).where(Call.state == CallState.DIAL_UNKNOWN)
    return await session.scalar(unknown) or 0


async def message_problems(session: AsyncSession) -> int:
    statement = select(func.count()).select_from(Proposal).where(has_message_problem)
    return await session.scalar(statement) or 0


async def values_by_status(
    session: AsyncSession, about: CallSelection, first: Day, last: Day
) -> Sequence[AnyRow]:
    statement = (
        select(FieldValue.status, func.count().label("values"))
        .join(Call, Call.id == FieldValue.call_id)
        .where(*between(Call.started_at, first, last), *selected(about))
        .group_by(FieldValue.status)
    )
    return (await session.execute(statement)).all()


async def decisions(session: AsyncSession, about: CallSelection, first: Day, last: Day) -> AnyRow:
    """Made on these days, whenever the call was: as orders and the list of requests count them."""
    took = func.extract("epoch", Approval.created_at - Proposal.created_at)
    statement = (
        select(
            func.count().label("decided"),
            func.count().filter(Approval.final_payload.is_not(None)).label("approved"),
            func.count().filter(was_changed).label("changed"),
            func.percentile_cont(0.5).within_group(took).label("median_seconds"),
        )
        .join(Proposal, Proposal.id == Approval.proposal_id)
        .join(Call, Call.id == Proposal.call_id)
        .where(*between(Approval.created_at, first, last), *selected(about))
    )
    return (await session.execute(statement)).one()


async def changed_payloads(
    session: AsyncSession, about: CallSelection, first: Day, last: Day
) -> Sequence[tuple[JsonObject, JsonObject]]:
    statement = (
        select(Approval.original_payload, Approval.final_payload)
        .join(Proposal, Proposal.id == Approval.proposal_id)
        .join(Call, Call.id == Proposal.call_id)
        .where(was_changed, *between(Approval.created_at, first, last), *selected(about))
    )
    rows = await session.execute(statement)
    return [(before, after) for before, after in rows if after is not None]


async def cost_of_calls(session: AsyncSession, about: CallSelection, first: Day, last: Day) -> int:
    statement = select(func.sum(Call.cost_paise))
    chosen = between(Call.started_at, first, last)
    return await session.scalar(statement.where(*chosen, *selected(about))) or 0


async def cost_of_models(session: AsyncSession, about: CallSelection, first: Day, last: Day) -> int:
    """With a filter on calls, only the requests that belong to such a call."""
    statement = select(func.sum(UsageEvent.cost_paise))
    statement = statement.where(*between(UsageEvent.created_at, first, last))
    if conditions := selected(about):
        statement = statement.join(Call, Call.id == UsageEvent.call_id).where(*conditions)
    return await session.scalar(statement) or 0

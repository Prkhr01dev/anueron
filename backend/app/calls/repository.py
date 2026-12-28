from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, Select, and_, delete, exists, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import Proposal
from app.calls import conditions
from app.calls.models import Call, CallSource, CallState, Run, Utterance
from app.calls.schemas import CallCriteria, CallExport, CallFilter
from app.calls.selection import selected
from app.calls.who import said_name, who
from app.contacts.models import Contact
from app.core.db import JsonObject
from app.core.paging import AnyRow, Slice, newest, paginate
from app.core.roles import StaffRole
from app.core.search import mentions
from app.core.spreadsheets import MAX_EXPORTED, chosen
from app.identity.models import Session, User
from app.playbooks.models import PlaybookVersion
from app.sarvam.models import UsageEvent

# After either of these, Sarvam alone knows how a phone call went.
AWAITING_OUTCOME = (CallState.DIALING, CallState.DIAL_UNKNOWN)
# Any fixed number, used by nothing else.
_SPENDING_LOCK = 7_200_001


async def lock_spending(session: AsyncSession) -> None:
    """Whoever holds this may check the cap and reserve money, one at a time."""
    await session.execute(select(func.pg_advisory_xact_lock(_SPENDING_LOCK)))


async def has_called(session: AsyncSession) -> bool:
    """One that never connected does not count."""
    unheard = [CallState.CANCELLED, CallState.NOT_REACHED]
    made = select(Call).where(Call.state.not_in(unheard)).exists()
    return bool(await session.scalar(select(made)))


async def has_connected(session: AsyncSession) -> bool:
    """Whether a call was made, leaving out one that is open and may never connect."""
    unheard = [CallState.CANCELLED, CallState.NOT_REACHED, CallState.QUEUED, CallState.IN_PROGRESS]
    made = select(Call).where(or_(Call.state.not_in(unheard), Call.interaction_id.is_not(None)))
    return bool(await session.scalar(select(made.exists())))


async def spent_paise(session: AsyncSession, *, since: datetime | None = None) -> int:
    """By the business in force, or by all of them inside `across_businesses`.

    A call counts on the day it begins. One that is still queued may begin today.
    """
    calls = select(func.coalesce(func.sum(Call.cost_paise), 0))
    requests = select(func.coalesce(func.sum(UsageEvent.cost_paise), 0))
    if since is not None:
        began = func.coalesce(Call.started_at, Call.created_at) >= since
        calls = calls.where(or_(began, Call.state == CallState.QUEUED))
        requests = requests.where(UsageEvent.created_at >= since)
    both = select(calls.scalar_subquery() + requests.scalar_subquery())
    return await session.scalar(both) or 0


async def call(session: AsyncSession, call_id: UUID) -> Call | None:
    return await session.get(Call, call_id)


async def lock_call(session: AsyncSession, call_id: UUID) -> Call | None:
    return await session.get(Call, call_id, with_for_update=True)


def _abandoned(queued_before: datetime, started_before: datetime) -> ColumnElement[bool]:
    return and_(
        Call.source == CallSource.BROWSER,
        or_(
            and_(Call.state == CallState.QUEUED, Call.created_at < queued_before),
            and_(Call.state == CallState.IN_PROGRESS, Call.started_at < started_before),
        ),
    )


async def businesses_with_abandoned(
    session: AsyncSession, *, queued_before: datetime, started_before: datetime
) -> Sequence[UUID]:
    """Across businesses."""
    statement = select(Call.business_id).where(_abandoned(queued_before, started_before))
    return (await session.scalars(statement.distinct())).all()


async def lock_abandoned(
    session: AsyncSession,
    *,
    queued_before: datetime,
    started_before: datetime,
    new_call_by: UUID | None,
) -> Sequence[Call]:
    replaced = and_(
        Call.source == CallSource.BROWSER,
        Call.state == CallState.QUEUED,
        Call.tester_id == new_call_by,
    )
    statement = select(Call).where(or_(_abandoned(queued_before, started_before), replaced))
    return (await session.scalars(statement.with_for_update(skip_locked=True))).all()


def _signed_in_staff() -> Select[UUID]:
    signed_in = exists().where(Session.user_id == User.id, Session.expires_at > func.now())
    return select(User.id).where(User.is_active, User.role.in_(list(StaffRole)), signed_in)


async def tester_may_go_on(session: AsyncSession, call_id: UUID) -> bool:
    allowed = exists().where(Call.id == call_id, Call.tester_id.in_(_signed_in_staff()))
    return bool(await session.scalar(select(allowed)))


async def begin_call(
    session: AsyncSession, nonce_hash: bytes, *, created_after: datetime, now: datetime
) -> tuple[UUID, JsonObject, str | None] | None:
    """One statement, so of two people with the same ticket only one gets the call."""
    statement = (
        update(Call)
        .where(
            Call.nonce_hash == nonce_hash,
            Call.state == CallState.QUEUED,
            Call.created_at > created_after,
            Call.tester_id.in_(_signed_in_staff()),
        )
        .values(state=CallState.IN_PROGRESS, started_at=now, nonce_hash=None)
        .returning(
            Call.id,
            Call.playbook_spec,
            select(Run.message).where(Run.id == Call.run_id).scalar_subquery().label("message"),
        )
    )
    row = (await session.execute(statement)).one_or_none()
    return (row.id, row.playbook_spec, row.message) if row else None


async def save_interaction(session: AsyncSession, call_id: UUID, interaction_id: str) -> None:
    """Only the first is kept: it names the recording."""
    statement = update(Call).where(Call.id == call_id, Call.interaction_id.is_(None))
    await session.execute(statement.values(interaction_id=interaction_id))


async def calls(session: AsyncSession, query: CallFilter) -> Slice[AnyRow]:
    return await paginate(session, _matching(query), Call.id, query)


async def calls_to_export(session: AsyncSession, query: CallExport) -> Slice[AnyRow]:
    return await newest(session, chosen(_matching(query), Call.id, query), Call.id, MAX_EXPORTED)


def _matching(query: CallCriteria) -> Select[*tuple[Any, ...]]:
    statement = select(
        Call.id,
        who.label("contact_name"),
        Call.playbook_spec["name"].astext.label("playbook"),
        Call.direction,
        Call.source,
        Call.state,
        Call.cost_paise,
        Call.recording_ms,
        Call.manager_answered,
        Call.started_at,
        Call.ended_at,
        Call.created_at,
    ).outerjoin(Contact, Contact.id == Call.contact_id)
    statement = statement.where(*selected(query), *mentions(query.q, Contact.name, said_name))
    if query.state:
        statement = statement.where(Call.state == query.state)
    if query.is_test is not None:
        test = and_(Call.source == CallSource.BROWSER, Call.run_id.is_(None))
        statement = statement.where(test == query.is_test)
    if query.step:
        statement = statement.where(conditions.reached(query.step))
    if query.needs:
        statement = statement.where(conditions.needs(query.needs))
    if query.value_status:
        statement = statement.where(conditions.has_value(query.value_status))
    if query.is_recorded is not None:
        statement = statement.where(Call.recording_ms.is_not(None) == query.is_recorded)
    if query.contact:
        statement = statement.where(Call.contact_id == query.contact)
    if query.weekday:
        statement = statement.where(conditions.weekday == query.weekday)
    if query.hour is not None:
        statement = statement.where(conditions.hour == query.hour)
    return statement


async def contact_name(session: AsyncSession, call: Call) -> str:
    statement = select(who).select_from(Call).outerjoin(Contact, Contact.id == Call.contact_id)
    name: str = (await session.scalars(statement.where(Call.id == call.id))).one()
    return name


async def proposals(session: AsyncSession, call_id: UUID) -> Sequence[Proposal]:
    statement = select(Proposal).where(Proposal.call_id == call_id).order_by(Proposal.id)
    return (await session.scalars(statement)).all()


async def playbook_version(session: AsyncSession, call: Call) -> int:
    return (await session.get_one(PlaybookVersion, call.playbook_version_id)).version


async def transcript(session: AsyncSession, call_id: UUID) -> Sequence[Utterance]:
    statement = select(Utterance).where(Utterance.call_id == call_id).order_by(Utterance.seq)
    return (await session.scalars(statement)).all()


async def replace_transcript(
    session: AsyncSession, call_id: UUID, lines: Sequence[Utterance]
) -> None:
    await session.execute(delete(Utterance).where(Utterance.call_id == call_id))
    session.add_all(lines)


@dataclass(frozen=True)
class AwaitedCall:
    id: UUID
    started_at: datetime
    provider_attempt_id: str | None
    phone_hash: bytes


async def awaiting_outcome(
    session: AsyncSession, *, started_before: datetime
) -> Sequence[AwaitedCall]:
    """Phone calls we made whose end nobody has told us."""
    statement = (
        select(Call.id, Call.started_at, Call.provider_attempt_id, Contact.phone_hash)
        .join(Contact, Contact.id == Call.contact_id)
        .where(_awaits_outcome(started_before))
    )
    return [
        AwaitedCall(id_, started_at, attempt_id, phone_hash)
        for id_, started_at, attempt_id, phone_hash in await session.execute(statement)
        if started_at
    ]


async def businesses_awaiting_outcome(
    session: AsyncSession, *, started_before: datetime
) -> Sequence[UUID]:
    """Across businesses."""
    statement = select(Call.business_id).where(_awaits_outcome(started_before))
    return (await session.scalars(statement.distinct())).all()


async def known_attempts(session: AsyncSession, ids: Collection[str]) -> Collection[str]:
    """Across businesses: which of these attempts already are somebody's call."""
    statement = select(Call.provider_attempt_id).where(Call.provider_attempt_id.in_(ids))
    return {found for found in await session.scalars(statement) if found}


def _awaits_outcome(started_before: datetime) -> ColumnElement[bool]:
    return and_(
        Call.source == CallSource.PHONE,
        Call.state.in_(AWAITING_OUTCOME),
        Call.started_at < started_before,
    )


async def update_call(session: AsyncSession, call_id: UUID, **values: object) -> None:
    await session.execute(update(Call).where(Call.id == call_id).values(**values))

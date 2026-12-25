from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import Select, and_, delete, exists, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import Proposal
from app.calls.models import Call, CallSource, CallState, Utterance
from app.calls.schemas import CallFilter
from app.calls.selection import selected
from app.contacts.models import Contact
from app.core.db import JsonObject
from app.core.paging import AnyRow, Slice, paginate
from app.core.roles import StaffRole
from app.core.search import mentions
from app.identity.models import Session, User
from app.playbooks.models import PlaybookVersion
from app.sarvam.models import UsageEvent

# Any fixed number, used by nothing else.
_SPENDING_LOCK = 7_200_001


async def lock_spending(session: AsyncSession) -> None:
    """Whoever holds this may check the cap and reserve money, one at a time."""
    await session.execute(select(func.pg_advisory_xact_lock(_SPENDING_LOCK)))


async def spent_paise(session: AsyncSession) -> int:
    calls, requests = (
        select(func.coalesce(func.sum(cost), 0)).scalar_subquery()
        for cost in (Call.cost_paise, UsageEvent.cost_paise)
    )
    return await session.scalar(select(calls + requests)) or 0


async def call(session: AsyncSession, call_id: UUID) -> Call | None:
    return await session.get(Call, call_id)


async def lock_call(session: AsyncSession, call_id: UUID) -> Call | None:
    return await session.get(Call, call_id, with_for_update=True)


async def lock_abandoned(
    session: AsyncSession,
    *,
    queued_before: datetime,
    started_before: datetime,
    new_call_by: UUID | None,
) -> Sequence[Call]:
    statement = (
        select(Call)
        .where(
            Call.source == CallSource.BROWSER,
            or_(
                and_(
                    Call.state == CallState.QUEUED,
                    or_(Call.created_at < queued_before, Call.tester_id == new_call_by),
                ),
                and_(Call.state == CallState.IN_PROGRESS, Call.started_at < started_before),
            ),
        )
        .with_for_update(skip_locked=True)
    )
    return (await session.scalars(statement)).all()


def _signed_in_staff() -> Select[UUID]:
    signed_in = exists().where(Session.user_id == User.id, Session.expires_at > func.now())
    return select(User.id).where(User.is_active, User.role.in_(list(StaffRole)), signed_in)


async def tester_may_go_on(session: AsyncSession, call_id: UUID) -> bool:
    allowed = exists().where(Call.id == call_id, Call.tester_id.in_(_signed_in_staff()))
    return bool(await session.scalar(select(allowed)))


async def begin_call(
    session: AsyncSession, nonce_hash: bytes, *, created_after: datetime, now: datetime
) -> tuple[UUID, JsonObject] | None:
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
        .returning(Call.id, Call.playbook_spec)
    )
    row = (await session.execute(statement)).one_or_none()
    return (row.id, row.playbook_spec) if row else None


async def save_interaction(session: AsyncSession, call_id: UUID, interaction_id: str) -> None:
    """Only the first is kept: it names the recording."""
    statement = update(Call).where(Call.id == call_id, Call.interaction_id.is_(None))
    await session.execute(statement.values(interaction_id=interaction_id))


async def calls(session: AsyncSession, query: CallFilter) -> Slice[AnyRow]:
    statement = select(
        Call.id,
        Contact.name.label("contact_name"),
        Call.playbook_spec["name"].astext.label("playbook"),
        Call.direction,
        Call.source,
        Call.state,
        Call.cost_paise,
        Call.recording_ms,
        Call.started_at,
        Call.ended_at,
        Call.created_at,
    ).outerjoin(Contact, Contact.id == Call.contact_id)
    statement = statement.where(*selected(query), *mentions(query.q, Contact.name))
    if query.state:
        statement = statement.where(Call.state == query.state)
    if query.direction:
        statement = statement.where(Call.direction == query.direction)
    return await paginate(session, statement, Call.id, query)


async def contact_name(session: AsyncSession, call: Call) -> str | None:
    return await session.scalar(select(Contact.name).where(Contact.id == call.contact_id))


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


async def update_call(session: AsyncSession, call_id: UUID, **values: object) -> None:
    await session.execute(update(Call).where(Call.id == call_id).values(**values))

from collections import defaultdict
from collections.abc import AsyncIterator, Collection, Mapping, Sequence
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Select, exists, func, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.actions.models import Approval, Proposal, ProposalEdit, ProposalStatus
from app.calls.models import Call, Utterance
from app.calls.selection import CallOutcome, CallSelection, exclusive_outcome, selected, visible_to
from app.core.paging import AnyRow, Slice, paginate
from app.core.roles import Role
from app.evidence.models import FieldValue, ValueEvidence, ValueStatus
from app.evidence.schemas import Quote
from app.jobs.models import Job
from app.notifications.models import Notification, NotificationStatus
from app.playbooks.models import PlaybookVersion
from app.results.schemas import ResultFilter


@asynccontextmanager
async def snapshot(session: AsyncSession) -> AsyncIterator[None]:
    """Every query inside sees the same moment, so counts still agree while calls are saved."""
    async with session.begin():
        await session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        yield


async def results(session: AsyncSession, query: ResultFilter, role: Role) -> Slice[AnyRow]:
    """Calls that were attempted. The others have no result."""
    statement = (
        select(
            Call.id,
            PlaybookVersion.playbook_id,
            PlaybookVersion.version.label("playbook_version"),
            Call.playbook_spec,
            exclusive_outcome.label("outcome"),
            Call.started_at,
        )
        .join(PlaybookVersion, PlaybookVersion.id == Call.playbook_version_id)
        .where(
            *selected(CallSelection(outcome=CallOutcome.ATTEMPTED)),
            *selected(query),
            *visible_to(role),
        )
    )
    return await paginate(session, statement, Call.id, query)


async def values_of(session: AsyncSession, call_ids: Collection[UUID]) -> Sequence[FieldValue]:
    statement = select(FieldValue).where(FieldValue.call_id.in_(call_ids))
    return (await session.scalars(statement.order_by(FieldValue.item_index))).all()


async def values_by_id(session: AsyncSession, ids: Collection[UUID]) -> Mapping[UUID, FieldValue]:
    values = await session.scalars(select(FieldValue).where(FieldValue.id.in_(ids)))
    return {value.id: value for value in values}


async def quotes_for(
    session: AsyncSession, value_ids: Collection[UUID]
) -> Mapping[UUID, list[Quote]]:
    statement = (
        select(ValueEvidence.field_value_id, Utterance)
        .join(Utterance, Utterance.id == ValueEvidence.utterance_id)
        .where(ValueEvidence.field_value_id.in_(value_ids))
        .order_by(Utterance.seq)
    )
    quotes = defaultdict(list)
    for value_id, said in await session.execute(statement):
        quotes[value_id].append(Quote(utterance_id=said.id, speaker=said.speaker, text=said.text))
    return quotes


def calls_in(selection: CallSelection, role: Role) -> Select[UUID]:
    return select(Call.id).where(*selected(selection), *visible_to(role))


async def outcomes(session: AsyncSession, call_ids: Collection[UUID]) -> Sequence[AnyRow]:
    statement = select(Call.id, Call.started_at, exclusive_outcome.label("outcome"))
    return await _newest_first(session, statement.where(Call.id.in_(call_ids)), Call.id)


async def undecided_proposals(
    session: AsyncSession, selection: CallSelection, role: Role
) -> Sequence[AnyRow]:
    statement = (
        select(Proposal.id, Proposal.call_id, Call.started_at, Proposal.action, Proposal.status)
        .join(Call, Call.id == Proposal.call_id)
        .where(
            Call.id.in_(calls_in(selection, role)),
            Proposal.status.in_([ProposalStatus.NEEDS_REVIEW, ProposalStatus.READY]),
        )
    )
    return await _newest_first(session, statement, Proposal.id)


async def unclear_values(
    session: AsyncSession, selection: CallSelection, role: Role
) -> Sequence[AnyRow]:
    rule = func.jsonb_build_object("use", Proposal.action, "from", FieldValue.field_key)
    in_a_proposal = exists().where(
        Proposal.call_id == Call.id,
        Call.playbook_spec["actions"].contains(func.jsonb_build_array(rule)),
    )
    statement = (
        select(FieldValue.id, FieldValue.call_id, Call.started_at, FieldValue.field_key)
        .join(Call, Call.id == FieldValue.call_id)
        .where(
            Call.id.in_(calls_in(selection, role)),
            FieldValue.status == ValueStatus.NEEDS_REVIEW,
            ~in_a_proposal,
        )
    )
    return await _newest_first(session, statement, FieldValue.id)


async def failed_messages(
    session: AsyncSession, selection: CallSelection, role: Role
) -> Sequence[AnyRow]:
    statement = (
        select(
            Notification.id,
            Proposal.call_id,
            Call.started_at,
            Proposal.id.label("proposal_id"),
            Notification.template,
            Notification.status,
            Notification.reason,
        )
        .join(Approval, Approval.id == Notification.approval_id)
        .join(Proposal, Proposal.id == Approval.proposal_id)
        .join(Call, Call.id == Proposal.call_id)
        .where(
            Call.id.in_(calls_in(selection, role)),
            Notification.status.in_([NotificationStatus.FAILED, NotificationStatus.UNKNOWN]),
        )
    )
    return await _newest_first(session, statement, Notification.id)


async def _newest_first(
    session: AsyncSession,
    statement: Select[*tuple[Any, ...]],
    id_column: InstrumentedAttribute[UUID],
) -> Sequence[AnyRow]:
    return (await session.execute(statement.order_by(id_column.desc()))).all()


async def last_change(
    session: AsyncSession, selection: CallSelection, role: Role
) -> datetime | None:
    calls = calls_in(selection, role)
    proposals = select(Proposal.id).where(Proposal.call_id.in_(calls))
    changes = union_all(
        select(func.coalesce(Call.ended_at, Call.started_at).label("at")).where(Call.id.in_(calls)),
        select(FieldValue.created_at).where(FieldValue.call_id.in_(calls)),
        # Checking a value changes it in place, so the check's own time counts.
        select(Job.last_run_at).where(Job.subject_id.in_(calls)),
        select(Proposal.created_at).where(Proposal.call_id.in_(calls)),
        select(ProposalEdit.created_at).where(ProposalEdit.proposal_id.in_(proposals)),
        select(Approval.created_at).where(Approval.proposal_id.in_(proposals)),
    ).subquery()
    latest: datetime | None = await session.scalar(select(func.max(changes.c.at)))
    return latest

from collections.abc import Sequence
from datetime import date as Day
from uuid import UUID

from sqlalchemy import ColumnElement, and_, desc, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import Approval, Proposal, ProposalEdit, ProposalStatus
from app.actions.registry import ActionRegistry
from app.actions.schemas import ProposalCriteria, ProposalFilter
from app.calls.conditions import OPEN
from app.calls.models import Call
from app.calls.selection import between, day_of, selected
from app.calls.who import said_name, who
from app.contacts.models import Contact
from app.core.paging import AnyRow, Slice, paginate
from app.core.search import mentions
from app.identity.models import User
from app.identity.repository import shown_name
from app.notifications.models import PROBLEMS, Notification

# Correlated by name, because a query that also reads approvals must not lend them its own.
was_changed = (
    exists()
    .where(Approval.proposal_id == Proposal.id, Approval.final_payload != Approval.original_payload)
    .correlate(Proposal)
)
has_message_problem = exists(
    select(Notification.id)
    .join(Approval, Approval.id == Notification.approval_id)
    .where(Approval.proposal_id == Proposal.id, Notification.status.in_(PROBLEMS))
    .correlate(Proposal)
)


async def proposals(
    session: AsyncSession, registry: ActionRegistry, query: ProposalFilter
) -> Slice[AnyRow]:
    statement = (
        select(Proposal.id, Proposal, Call, who.label("contact_name"))
        .join(Call, Call.id == Proposal.call_id)
        .outerjoin(Contact, Contact.id == Call.contact_id)
        .where(*_chosen(registry, query))
    )
    return await paginate(session, statement, Proposal.id, query)


async def days(
    session: AsyncSession, registry: ActionRegistry, query: ProposalCriteria
) -> Sequence[AnyRow]:
    statement = (
        select(day_of(Proposal.created_at).label("date"), func.count().label("count"))
        .join(Call, Call.id == Proposal.call_id)
        .outerjoin(Contact, Contact.id == Call.contact_id)
        .where(*_chosen(registry, query))
        .group_by("date")
        .order_by(desc("date"))
    )
    return (await session.execute(statement)).all()


def _chosen(registry: ActionRegistry, query: ProposalCriteria) -> list[ColumnElement[bool]]:
    conditions = selected(query)
    if query.q:
        named = mentions(query.q, Contact.name, said_name)
        conditions.append(or_(*named, *_asking_for(registry, query.q)))
    if query.status:
        conditions.append(Proposal.status == query.status)
    if query.is_open is not None:
        conditions.append(Proposal.status.in_(OPEN) == query.is_open)
    if query.is_changed is not None:
        conditions.append(was_changed == query.is_changed)
    if query.has_message_problem is not None:
        conditions.append(has_message_problem == query.has_message_problem)
    if query.decided_from or query.decided_to:
        decided = between(Approval.created_at, query.decided_from, query.decided_to)
        conditions.append(Proposal.id.in_(select(Approval.proposal_id).where(*decided)))
    return conditions


def _asking_for(registry: ActionRegistry, q: str) -> list[ColumnElement[bool]]:
    actions = [registry[key] for key in registry]
    return [
        and_(Proposal.action == action.key, action.mentions(q))
        for action in actions
        if action.mentions
    ]


async def counts(session: AsyncSession, decided_from: Day) -> AnyRow:
    """In one statement, so that a decision made meanwhile is in exactly one of them."""
    decided = select(func.count()).select_from(Approval)
    statement = select(
        func.count().label("count"),
        func.count().filter(Proposal.status == ProposalStatus.READY).label("ready"),
        func.count().filter(Proposal.status == ProposalStatus.NEEDS_REVIEW).label("needs_review"),
        decided.where(*between(Approval.created_at, decided_from, None))
        .scalar_subquery()
        .label("decided"),
    )
    return (await session.execute(statement.where(Proposal.status.in_(OPEN)))).one()


async def proposal(session: AsyncSession, proposal_id: UUID) -> Proposal | None:
    return await session.get(Proposal, proposal_id)


async def lock_proposal(session: AsyncSession, proposal_id: UUID) -> Proposal | None:
    """Edits and decisions take this lock first, so two people act one after the other."""
    return await session.get(Proposal, proposal_id, with_for_update=True)


async def lock_proposal_for(session: AsyncSession, call_id: UUID, action: str) -> Proposal | None:
    statement = select(Proposal).where(Proposal.call_id == call_id, Proposal.action == action)
    return await session.scalar(statement.with_for_update())


async def call_of(session: AsyncSession, proposal: Proposal) -> Call:
    return await session.get_one(Call, proposal.call_id)


async def edits(session: AsyncSession, proposal_id: UUID) -> Sequence[AnyRow]:
    statement = (
        select(
            ProposalEdit.from_version,
            ProposalEdit.before,
            ProposalEdit.after,
            ProposalEdit.created_at,
            shown_name.label("edited_by"),
        )
        .join(User, User.id == ProposalEdit.edited_by)
        .where(ProposalEdit.proposal_id == proposal_id)
        .order_by(ProposalEdit.from_version)
    )
    return (await session.execute(statement)).all()


async def decision(session: AsyncSession, proposal_id: UUID) -> AnyRow | None:
    statement = (
        select(
            Approval.decision,
            Approval.proposal_version,
            Approval.reason,
            Approval.created_at,
            shown_name.label("decided_by"),
        )
        .join(User, User.id == Approval.decided_by)
        .where(Approval.proposal_id == proposal_id)
    )
    return (await session.execute(statement)).one_or_none()

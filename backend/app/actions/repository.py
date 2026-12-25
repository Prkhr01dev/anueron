from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import Approval, Proposal, ProposalEdit, ProposalStatus
from app.actions.schemas import ProposalFilter
from app.calls.models import Call
from app.calls.selection import selected
from app.contacts.models import Contact
from app.core.paging import AnyRow, Slice, paginate
from app.core.search import mentions
from app.identity.models import User

OPEN = (ProposalStatus.NEEDS_REVIEW, ProposalStatus.READY)


async def proposals(session: AsyncSession, query: ProposalFilter) -> Slice[AnyRow]:
    statement = (
        select(Proposal.id, Proposal, Call, Contact.name.label("contact_name"))
        .join(Call, Call.id == Proposal.call_id)
        .outerjoin(Contact, Contact.id == Call.contact_id)
        .where(*selected(query), *mentions(query.q, Contact.name))
    )
    if query.status:
        statement = statement.where(Proposal.status == query.status)
    if query.is_open is not None:
        statement = statement.where(Proposal.status.in_(OPEN) == query.is_open)
    return await paginate(session, statement, Proposal.id, query)


async def count_open(session: AsyncSession) -> int:
    count = select(func.count()).select_from(Proposal).where(Proposal.status.in_(OPEN))
    return await session.scalar(count) or 0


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
            User.email.label("edited_by"),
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
            User.email.label("decided_by"),
        )
        .join(User, User.id == Approval.decided_by)
        .where(Approval.proposal_id == proposal_id)
    )
    return (await session.execute(statement)).one_or_none()

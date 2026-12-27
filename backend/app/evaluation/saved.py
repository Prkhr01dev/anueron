"""What the system saved about the calls being measured. Reads only."""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import Approval, Decision, Proposal
from app.calls.ending import FETCH_RECORDING
from app.calls.models import Call, CallState
from app.commerce.models import Order, Product, StockMovement
from app.core.schemas import IST
from app.evaluation.inputs import Refused
from app.evidence.models import FieldValue
from app.evidence.repository import values_of
from app.jobs.models import Job, JobStatus
from app.jobs.queue import has_open_jobs
from app.playbooks.spec import PlaybookSpec
from app.sarvam.models import UsageEvent

_OVER = (CallState.COMPLETED, CallState.ENDED_EARLY, CallState.NOT_REACHED)


@dataclass(frozen=True)
class SavedCall:
    spec: PlaybookSpec
    state: CallState
    called_on: date
    values: Sequence[FieldValue]
    units: Mapping[str, str]
    """Of each product named in a value, by its ID."""
    seconds_to_proposal: float | None
    """From the saved recording to the first proposal. None if there was no proposal."""


async def saved_call(session: AsyncSession, persona: str, call_id: UUID) -> SavedCall:
    call = await session.get(Call, call_id)
    if call is None or call.started_at is None:
        raise Refused(f"{persona}: its call is not in this database.")
    if call.erased_at:
        raise Refused(f"{persona}: what was said in its call has been deleted.")
    if call.state not in _OVER or await has_open_jobs(session, [call_id]):
        raise Refused(f"{persona}: its call is still being processed.")
    values = await values_of(session, call_id)
    return SavedCall(
        spec=PlaybookSpec.model_validate(call.playbook_spec),
        state=call.state,
        called_on=call.started_at.astimezone(IST).date(),
        values=values,
        units=await _units(session, values),
        seconds_to_proposal=await _seconds_to_proposal(session, call_id),
    )


async def _units(session: AsyncSession, values: Sequence[FieldValue]) -> Mapping[str, str]:
    lines = [value.value for value in values if isinstance(value.value, dict)]
    ids = [UUID(line["item_id"]) for line in lines if line.get("item_id")]
    rows = await session.execute(select(Product.id, Product.unit).where(Product.id.in_(ids)))
    return {str(row.id): row.unit for row in rows}


async def _seconds_to_proposal(session: AsyncSession, call_id: UUID) -> float | None:
    recorded = select(Job.last_run_at).where(
        Job.subject_id == call_id, Job.kind == FETCH_RECORDING, Job.status == JobStatus.DONE
    )
    proposed = select(func.min(Proposal.created_at)).where(Proposal.call_id == call_id)
    began, ready = await session.scalar(recorded), await session.scalar(proposed)
    return (ready - began).total_seconds() if began and ready else None


async def unapproved_changes(session: AsyncSession) -> int:
    """Of the whole business. Counted from the rows, not assumed from the constraints.

    Stock that a person imported or typed in is that person's own decision, so it needs no approval.
    """
    approved = select(Approval.id).where(Approval.decision == Decision.APPROVED)
    orders = select(func.count()).where(Order.approval_id.not_in(approved))
    movements = select(func.count()).where(
        StockMovement.imported_by.is_(None),
        StockMovement.entered_by.is_(None),
        StockMovement.approval_id.is_(None) | StockMovement.approval_id.not_in(approved),
    )
    return (await session.scalar(orders) or 0) + (await session.scalar(movements) or 0)


async def versions(session: AsyncSession, call_ids: Collection[UUID]) -> list[tuple[str, str]]:
    """Every model that worked on these calls, with its prompt."""
    statement = (
        select(UsageEvent.model, UsageEvent.prompt_version)
        .where(UsageEvent.call_id.in_(call_ids))
        .distinct()
        .order_by(UsageEvent.model, UsageEvent.prompt_version)
    )
    return [(row.model, row.prompt_version) for row in await session.execute(statement)]

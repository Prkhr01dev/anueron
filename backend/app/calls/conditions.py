"""What else a list of calls can be asked for. The dashboard counts with the same conditions."""

from collections.abc import Mapping
from enum import StrEnum
from typing import Any

from sqlalchemy import ColumnElement, Integer, and_, cast, exists, func, or_, select
from sqlalchemy.orm import InstrumentedAttribute

from app.actions.models import Approval, Proposal, ProposalStatus
from app.calls.models import Call, CallSource, CallState
from app.commerce.models import Order
from app.core.schemas import IST
from app.evidence.models import FieldValue, ValueStatus
from app.jobs.models import Job, JobStatus
from app.jobs.queue import SIDE_JOBS

OPEN = (ProposalStatus.NEEDS_REVIEW, ProposalStatus.READY)


class CallStep(StrEnum):
    """How far a call got. A call at one step is also at every step before it."""

    COMPLETED = "completed"
    REQUEST = "request"
    APPROVED = "approved"
    ORDER = "order"


class CallNeed(StrEnum):
    """What a person still has to do about a call, apart from deciding its requests."""

    VALUE_CHECK = "value_check"
    READING = "reading"


_approved = and_(Proposal.call_id == Call.id, Proposal.status == ProposalStatus.APPROVED)
_REACHED: Mapping[CallStep, ColumnElement[bool]] = {
    CallStep.COMPLETED: Call.state == CallState.COMPLETED,
    CallStep.REQUEST: exists().where(Proposal.call_id == Call.id),
    CallStep.APPROVED: exists().where(_approved),
    CallStep.ORDER: exists(
        select(Order.id)
        .join(Approval, Approval.id == Order.approval_id)
        .join(Proposal, Proposal.id == Approval.proposal_id)
        .where(_approved)
    ),
}


def reached(step: CallStep) -> ColumnElement[bool]:
    steps = list(CallStep)
    return and_(*(_REACHED[each] for each in steps[: steps.index(step) + 1]))


opt_out_unknown = and_(
    Call.source == CallSource.PHONE,
    Call.erased_at.is_(None),
    or_(
        Call.state.in_(
            [
                CallState.DIALING,
                CallState.DIAL_UNKNOWN,
                CallState.IN_PROGRESS,
                CallState.PROCESSING,
            ]
        ),
        and_(Call.state == CallState.COMPLETED, Call.opt_out.is_(None)),
        # Somebody may have talked, but we never found the conversation.
        and_(
            Call.state == CallState.ENDED_EARLY,
            Call.interaction_id.is_(None),
            Call.opt_out.is_(None),
        ),
    ),
)
"""A phone call in which the person may have asked not to be called, and nobody knows yet."""


def value_waits() -> ColumnElement[bool]:
    """An unclear value that no request is built on. With a request, the request is what waits."""
    rule = func.jsonb_build_object("use", Proposal.action, "from", FieldValue.field_key)
    # Tied to the query around it. Else a request on any call would hide the values of all others.
    in_a_proposal = (
        exists()
        .where(
            Proposal.call_id == Call.id,
            Call.playbook_spec["actions"].contains(func.jsonb_build_array(rule)),
        )
        .correlate(Call, FieldValue)
    )
    return and_(FieldValue.status == ValueStatus.NEEDS_REVIEW, ~in_a_proposal)


def needs(need: CallNeed) -> ColumnElement[bool]:
    if need is CallNeed.READING:
        return exists().where(
            Job.subject_id == Call.id,
            Job.status == JobStatus.FAILED,
            Job.kind.not_in(SIDE_JOBS),
        )
    return exists().where(FieldValue.call_id == Call.id, value_waits())


def has_value(status: ValueStatus) -> ColumnElement[bool]:
    return exists().where(FieldValue.call_id == Call.id, FieldValue.status == status)


def _part(name: str, moment: InstrumentedAttribute[Any]) -> ColumnElement[int]:
    return cast(func.extract(name, func.timezone(IST.key, moment)), Integer)


weekday = _part("isodow", Call.started_at)
"""In India, from 1 for Monday to 7 for Sunday."""
hour = _part("hour", Call.started_at)
"""In India, from 0 to 23."""

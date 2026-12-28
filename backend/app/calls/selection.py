"""Which calls a day's counts are made of. Counts and lists share it, so they cannot disagree."""

from collections.abc import Mapping
from datetime import date as Day
from datetime import datetime, time, timedelta
from enum import StrEnum
from typing import Annotated, Any
from uuid import UUID

from pydantic import ConfigDict, Field
from sqlalchemy import ColumnElement, Date, and_, case, cast, exists, func, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import InstrumentedAttribute

from app.calls.models import Call, CallSource, CallState, Direction
from app.contacts.models import Consent, ConsentPurpose
from app.core.fields import PERSONAL
from app.core.roles import Role
from app.core.schemas import IST, Schema
from app.evidence.models import FieldValue, ValueStatus
from app.playbooks.models import PlaybookVersion


class CallOutcome(StrEnum):
    ATTEMPTED = "attempted"
    CONNECTED = "connected"
    COMPLETED = "completed"
    ENDED_EARLY = "ended_early"
    NOT_REACHED = "not_reached"
    PROCESSING = "processing"


# Every attempted call is in exactly one of these, so together they add up to the attempted calls.
EXCLUSIVE: Mapping[CallOutcome, tuple[CallState, ...]] = {
    CallOutcome.COMPLETED: (CallState.COMPLETED,),
    CallOutcome.ENDED_EARLY: (CallState.ENDED_EARLY,),
    CallOutcome.NOT_REACHED: (CallState.NOT_REACHED,),
    CallOutcome.PROCESSING: (
        CallState.DIALING,
        CallState.DIAL_UNKNOWN,
        CallState.IN_PROGRESS,
        CallState.PROCESSING,
    ),
}
exclusive_outcome = case(
    *((Call.state.in_(states), outcome.value) for outcome, states in EXCLUSIVE.items())
)

_CONDITIONS: Mapping[CallOutcome, ColumnElement[bool]] = {
    CallOutcome.ATTEMPTED: Call.state.not_in([CallState.QUEUED, CallState.CANCELLED]),
    CallOutcome.CONNECTED: or_(
        Call.state.in_([CallState.COMPLETED, CallState.ENDED_EARLY, CallState.PROCESSING]),
        # Until Sarvam names the conversation, nobody may have been reached yet.
        and_(Call.state == CallState.IN_PROGRESS, Call.interaction_id.is_not(None)),
    ),
    **{outcome: Call.state.in_(states) for outcome, states in EXCLUSIVE.items()},
}


# Bounded, because PostgreSQL and Python fail on the calendar's far ends.
CallDay = Annotated[Day, Field(ge=Day(2000, 1, 1), le=Day(2100, 1, 1))]


class DayRange(Schema):
    """`from` and `to` in an address: days in India, both included. Either side may stay open."""

    model_config = ConfigDict(validate_by_name=True)

    first: CallDay | None = Field(default=None, alias="from")
    last: CallDay | None = Field(default=None, alias="to")


class CallSelection(DayRange):
    """`from`, `to` and `date` ask on which day in India the call started."""

    date: CallDay | None = None
    playbook: UUID | None = None
    direction: Direction | None = None
    outcome: CallOutcome | None = None


def on_day(moment: InstrumentedAttribute[Any], day: Day) -> ColumnElement[bool]:
    """Within that day in India."""
    return and_(*between(moment, day, day))


def between(
    moment: InstrumentedAttribute[Any], first: Day | None, last: Day | None
) -> list[ColumnElement[bool]]:
    """From the start of the first day to the end of the last one, in India."""
    conditions: list[ColumnElement[bool]] = []
    if first:
        conditions.append(moment >= datetime.combine(first, time(), IST))
    if last:
        conditions.append(moment < datetime.combine(last + timedelta(days=1), time(), IST))
    return conditions


def day_of(moment: InstrumentedAttribute[Any]) -> ColumnElement[Day]:
    """The day it was in India, to count by. The same days as `on_day`."""
    return cast(func.timezone(IST.key, moment), Date)


def selected(selection: CallSelection) -> list[ColumnElement[bool]]:
    conditions = between(Call.started_at, selection.first, selection.last)
    if selection.date:
        conditions.append(on_day(Call.started_at, selection.date))
    if selection.playbook:
        versions = select(PlaybookVersion.id).where(
            PlaybookVersion.playbook_id == selection.playbook
        )
        conditions.append(Call.playbook_version_id.in_(versions))
    if selection.direction:
        conditions.append(Call.direction == selection.direction)
    if selection.outcome:
        conditions.append(_CONDITIONS[selection.outcome])
    return conditions


def visible_to(role: Role) -> list[ColumnElement[bool]]:
    """Demo visitors see calls marked public, for as long as the contact agrees (SECURITY A4, C1).

    A browser call without a contact is one of our own testers, whom no consent row can name.
    """
    if role is not Role.DEMO:
        return []
    agreed = exists().where(
        Consent.contact_id == Call.contact_id,
        Consent.purpose == ConsentPurpose.PUBLIC_DEMO,
        Consent.withdrawn_at.is_(None),
    )
    own_test = and_(Call.contact_id.is_(None), Call.source == CallSource.BROWSER)
    return [Call.is_public_demo.is_(True), or_(agreed, own_test), ~may_name_an_address()]


def may_name_an_address() -> ColumnElement[bool]:
    """Then the whole call stays private: the same words stand in its transcript and recording.

    So does a call that nobody has read yet.
    """
    fields = func.jsonb_array_elements(Call.playbook_spec["fields"], type_=JSONB)
    asked = fields.column_valued("asked_for")
    unsaid = (
        exists()
        .where(
            FieldValue.call_id == Call.id,
            FieldValue.field_key == asked["key"].astext,
            FieldValue.status.in_([ValueStatus.NOT_STATED, ValueStatus.REFUSED]),
        )
        # Two levels down, SQLAlchemy would read `calls` anew, and any call's answer would count.
        .correlate_except(FieldValue)
    )
    is_personal = asked["type"].astext.in_(sorted(PERSONAL))
    return select(asked).where(is_personal, ~unsaid).exists()

"""Everything a stranger may see, listed field by field (SECURITY A5).

Written apart from the staff's models on purpose, so a field added there never appears here. Nothing
here may hold a contact's ID, name or phone, a cost, or the way to a whole recording or transcript.
"""

from datetime import date
from typing import Annotated
from uuid import UUID

from pydantic import Field, SecretStr

from app.actions.models import ProposalStatus
from app.calls.models import Speaker
from app.calls.selection import CallOutcome
from app.core.fields import FieldType
from app.core.paging import Page
from app.core.schemas import Schema
from app.evidence.models import ValueStatus
from app.results.schemas import Labelled


class DemoVisit(Schema):
    key: Annotated[SecretStr, Field(max_length=200)]


class DemoCall(Schema):
    id: UUID
    playbook: str
    outcome: CallOutcome
    day: date
    """In India. The exact time is left out, as it could help to recognise a person."""


class DemoCalls(Page[DemoCall], Labelled):
    pass


class DemoQuote(Schema):
    speaker: Speaker
    text: str


class DemoLine(Schema):
    """One thing the contact asked for."""

    name: str | None
    quantity: float | None
    unit: str | None
    item: str | None
    """The product in the catalogue that the words mean."""


class DemoValue(Schema):
    id: UUID
    question: str
    type: FieldType
    status: ValueStatus
    value: DemoLine | str | int | float | bool | None
    quotes: list[DemoQuote]
    has_clip: bool


class DemoRequest(Schema):
    """What the call prepared for a person to approve."""

    action: str
    status: ProposalStatus


class DemoCallDetail(DemoCall, Labelled):
    values: list[DemoValue]
    requests: list[DemoRequest]

from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, StringConstraints

from app.core.phone import normalise_phone
from app.core.schemas import Schema


class StartOfCall(Schema):
    """What the agent's `on_start` hook sends."""

    # Sarvam documents no variable for it, so it may be missing.
    agent_phone_number: Annotated[str, StringConstraints(max_length=100)] | None = None
    # A browser call goes by our own ID. For a phone call it is the caller's number, which only says
    # that this is one: never stored or logged.
    user_identifier: Annotated[str, StringConstraints(max_length=200)] | None = None


class Briefing(Schema):
    """The agent variables for one call. The greeting must be `opening` and nothing else."""

    opening: str
    goal: str
    questions: str
    hand_over_when: str
    hand_over_how: str
    languages: str
    # Not for the model either: the number Sarvam rings when the agent uses `call_transfer`.
    # Empty when the owner has set none.
    manager_phone: str
    # Not for the model: the product lookup tool sends it back, to say whose products it means.
    business: str


class LineAssignment(Schema):
    phone: Annotated[str, AfterValidator(normalise_phone)]
    playbook_id: UUID


class LinePlaybook(Schema):
    playbook_id: UUID


class LineManager(Schema):
    phone: Annotated[str, AfterValidator(normalise_phone)] | None
    """Null takes the number away. Callers who ask for a person are then promised a call back."""


class PhoneLineDetail(Schema):
    id: UUID
    phone_last4: str
    manager_phone_last4: str | None
    playbook_id: UUID
    playbook: str

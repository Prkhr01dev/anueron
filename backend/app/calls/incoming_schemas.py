from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, StringConstraints

from app.core.phone import normalise_phone
from app.core.schemas import Schema


class StartOfCall(Schema):
    """What the agent's `on_start` hook sends: nothing about the caller, as nothing needs it."""

    # Sarvam documents no variable for it, so it may be missing.
    agent_phone_number: Annotated[str, StringConstraints(max_length=100)] | None = None


class Briefing(Schema):
    """The agent variables for one call. The greeting must be `opening` and nothing else."""

    opening: str
    goal: str
    questions: str
    hand_over_when: str
    languages: str
    # Not for the model: the product lookup tool sends it back, to say whose products it means.
    business: str


class LineAssignment(Schema):
    phone: Annotated[str, AfterValidator(normalise_phone)]
    playbook_id: UUID


class PhoneLineDetail(Schema):
    id: UUID
    phone_last4: str
    playbook_id: UUID
    playbook: str

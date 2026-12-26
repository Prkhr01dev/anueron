from enum import StrEnum
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AfterValidator, Field, StringConstraints, model_validator

from app.calls.models import CallSource, CallState, NotCalled
from app.contacts.models import ContactKind
from app.core.phone import without_phone
from app.core.schemas import Schema, UtcDatetime
from app.core.search import SearchText
from app.playbooks.text import PlainText

# Spoken as it is, so it follows the rules of playbook text. A number in it would be saved readable.
RunMessage = Annotated[PlainText, StringConstraints(max_length=300), AfterValidator(without_phone)]


class Audience(Schema):
    """Everyone, or a filter as on the contacts page, or chosen people. Never a mix."""

    everyone: bool = False
    kind: ContactKind | None = None
    q: SearchText | None = None
    contact_ids: Annotated[list[UUID], Field(max_length=500)] = Field(default_factory=list)

    @model_validator(mode="after")
    def _is_one_choice(self) -> Self:
        ways = [self.everyone, self.kind is not None or self.q is not None, bool(self.contact_ids)]
        if sum(ways) != 1:
            raise ValueError("choose everyone, a filter, or people, and only one of them")
        return self


class RunPlan(Schema):
    playbook_id: UUID
    audience: Audience
    message: RunMessage | None = None


class NewRun(RunPlan):
    seen: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    """From the preview the owner looked at. If anything changed since, nothing is launched."""
    is_not_advertising: Literal[True]
    """The owner's own word for it (SECURITY C10). It is kept with the launch."""


class Exclusion(StrEnum):
    """Why someone is left out. Each person has the first that applies."""

    SUPPRESSED = "suppressed"
    NO_CONSENT = "no_consent"
    IN_OPEN_RUN = "in_open_run"


class PlannedPerson(Schema):
    id: UUID
    name: str | None
    kind: ContactKind
    phone_last4: str


class People(Schema):
    """All of them counted, the first 100 shown."""

    count: int
    items: list[PlannedPerson]


class ExcludedPeople(People):
    reason: Exclusion


class RunPreview(Schema):
    playbook_version: int
    spoken_opening: str
    """The first words of each call, with the message in its place."""
    eligible: People
    excluded: list[ExcludedPeople]
    highest_cost_paise: int
    is_over_cap: bool
    """Phone calls that could pass the spend cap cannot be launched."""
    calls_are_off: bool
    """The kill switch: no call can start, not even in the browser, so nothing is launched."""
    can_dial: bool
    why_not: str | None
    seen: str


class RunState(StrEnum):
    LIVE = "live"  # someone is still to be called, or on the phone
    FINISHED = "finished"
    STOPPED = "stopped"


class PeopleInState(Schema):
    state: CallState | None
    """Of the person's latest call. None: not called yet. Cancelled: nobody may call them now."""
    count: int


class RunSummary(Schema):
    id: UUID
    playbook_id: UUID
    playbook: str
    playbook_version: int
    source: CallSource
    state: RunState
    people: int
    counts: list[PeopleInState]
    """They add up to `people`."""
    message: str | None
    created_at: UtcDatetime
    stopped_at: UtcDatetime | None


class PersonInRun(PlannedPerson):
    call_id: UUID | None
    state: CallState | None
    """As in `PeopleInState`."""
    refusal: NotCalled | None
    can_call: bool
    """Staff may start a browser call to this person now."""

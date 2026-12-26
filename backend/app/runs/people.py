"""Calling someone from a run in the browser, while phones are not dialled."""

from dataclasses import replace
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import OPEN_STATES, CallSource, NotCalled
from app.calls.schemas import RunPersonId
from app.core.errors import Conflict, found
from app.core.paging import AnyRow
from app.runs import repository
from app.runs.gate import Person, refusal_of

_REFUSED = {
    NotCalled.STOPPED: "This run was stopped.",
    NotCalled.SUPPRESSED: "This person asked not to be called.",
    NotCalled.NO_CONSENT: "This person has not agreed to be called.",
    NotCalled.ALREADY_REACHED: "This person was already reached in this run.",
    NotCalled.TOO_MANY_ATTEMPTS: "This person was already called twice in this run.",
}


def facts(row: AnyRow) -> Person:
    return Person(
        run_is_stopped=row.run_is_stopped,
        is_suppressed=row.is_suppressed,
        has_consent=row.has_consent,
        was_reached=row.was_reached,
        attempts=row.attempts,
    )


def can_call(row: AnyRow) -> bool:
    return (
        row.source is CallSource.BROWSER
        and row.state not in OPEN_STATES
        and refusal_of(facts(row)) is None
    )


def why_not_called(row: AnyRow) -> NotCalled | None:
    """A phone call keeps its own refusal. In the browser no call is made of one, so it is asked."""
    if row.refusal or row.source is not CallSource.BROWSER:
        refusal: NotCalled | None = row.refusal
        return refusal
    if row.was_reached or row.state in OPEN_STATES:
        return None
    person = facts(row)
    # The end of the run explains only those whom nothing else held back.
    return refusal_of(replace(person, run_is_stopped=False)) or refusal_of(person)


async def next_attempt(session: AsyncSession, person: RunPersonId, version_id: UUID) -> int:
    """Joins the transaction that adds the call. The caller holds the spending lock."""
    row = await repository.person(session, person.run_id, person.contact_id)
    row = found(row if row and row.playbook_version_id == version_id else None, "Person in the run")
    if row.source is not CallSource.BROWSER:
        raise Conflict("This run calls people by phone.")
    if row.state in OPEN_STATES:
        raise Conflict("Someone is already calling this person.")
    if refusal := refusal_of(facts(row)):
        raise Conflict(_REFUSED[refusal])
    attempts: int = row.attempts
    return attempts + 1

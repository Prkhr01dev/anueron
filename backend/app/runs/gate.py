"""Whether one person may be called now (SECURITY C1 to C3, C5, C9, C11 and B3).

Pure, so every rule can be tested. The worker asks it immediately before it dials.
"""

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from enum import StrEnum

from app.calls.models import NotCalled
from app.core.config import Settings
from app.core.schemas import IST

CALLS_FROM, CALLS_UNTIL = time(10), time(19)
MAX_ATTEMPTS = 2
# The calls we ring at the same time. It also leaves time to stop a run.
MAX_AT_ONCE = 5
_BUSY_WAIT = timedelta(minutes=1)
_READING_WAIT = timedelta(minutes=5)


class EarlierCall(StrEnum):
    """A phone call with this person, in any business, that may hold an opt-out we do not know."""

    BEING_READ = "being_read"
    UNREADABLE = "unreadable"  # its jobs gave up


@dataclass(frozen=True)
class Person:
    """What we know of one person in one run. Attempts are the calls already made."""

    run_is_stopped: bool
    is_suppressed: bool
    has_consent: bool
    was_reached: bool
    attempts: int
    earlier_call: EarlierCall | None = None
    """Asked only before a phone rings. In a browser call nobody's does."""


@dataclass(frozen=True)
class Line:
    """What the phone line allows. `problem` is what `phone_problem` found."""

    problem: NotCalled | None
    calls_now: int
    is_over_cap: bool
    """The highest cost of this call is already counted, reserved when the run was launched."""


@dataclass(frozen=True)
class Wait:
    """Nothing is wrong, but the call must not be made before this time."""

    reason: str
    until: datetime


def phone_problem(settings: Settings, *, may_reach_people: bool) -> NotCalled | None:
    """Why this business may dial no phone at all."""
    if not settings.calls_enabled:
        return NotCalled.CALLS_OFF
    if not settings.outbound_number_declared:
        return NotCalled.NOT_DECLARED
    if settings.outbound_line is None:
        return NotCalled.NOT_SET_UP
    if not may_reach_people:
        return NotCalled.NOT_ALLOWED
    return None


def refusal_of(person: Person) -> NotCalled | None:
    """The rules that hold for every way of calling someone, a browser call included."""
    if person.run_is_stopped:
        return NotCalled.STOPPED
    if person.is_suppressed:
        return NotCalled.SUPPRESSED
    if not person.has_consent:
        return NotCalled.NO_CONSENT
    if person.was_reached:
        return NotCalled.ALREADY_REACHED
    if person.attempts >= MAX_ATTEMPTS:
        return NotCalled.TOO_MANY_ATTEMPTS
    return None


def may_dial(person: Person, line: Line, now: datetime) -> NotCalled | Wait | None:
    """None: dial. A refusal is final. A wait keeps the call for later."""
    if refusal := refusal_of(person) or line.problem:
        return refusal
    if person.earlier_call is EarlierCall.UNREADABLE:
        return NotCalled.EARLIER_CALL_UNREAD
    if line.is_over_cap:
        return NotCalled.SPEND_CAP
    opens = _next_calling_time(now)
    if opens > now:
        return Wait("outside_calling_hours", opens)
    if person.earlier_call is EarlierCall.BEING_READ:
        return Wait("earlier_call_being_read", now + _READING_WAIT)
    if line.calls_now >= MAX_AT_ONCE:
        return Wait("other_calls_first", now + _BUSY_WAIT)
    return None


def _next_calling_time(now: datetime) -> datetime:
    """`now` itself during calling hours."""
    here = now.astimezone(IST)
    if CALLS_FROM <= here.time() < CALLS_UNTIL:
        return now
    day = here.date() + timedelta(days=here.time() >= CALLS_UNTIL)
    return datetime.combine(day, CALLS_FROM, IST)

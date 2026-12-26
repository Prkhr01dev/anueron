"""Every rule of the call gate, on its own (SECURITY C1 to C3, C9, C11 and B3)."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from app.calls.models import NotCalled
from app.core.config import Settings
from app.core.schemas import IST
from app.runs.gate import (
    MAX_AT_ONCE,
    EarlierCall,
    Line,
    Person,
    Wait,
    may_dial,
    phone_problem,
    refusal_of,
)

NOON = datetime(2026, 12, 25, 12, tzinfo=IST)
WILLING = Person(
    run_is_stopped=False, is_suppressed=False, has_consent=True, was_reached=False, attempts=0
)
FREE = Line(problem=None, calls_now=0, is_over_cap=False)


def test_a_willing_person_is_called_during_calling_hours() -> None:
    assert may_dial(WILLING, FREE, NOON) is None


@pytest.mark.parametrize(
    ("change", "refusal"),
    [
        ({"run_is_stopped": True}, NotCalled.STOPPED),
        ({"is_suppressed": True}, NotCalled.SUPPRESSED),
        ({"has_consent": False}, NotCalled.NO_CONSENT),
        ({"was_reached": True}, NotCalled.ALREADY_REACHED),
        ({"attempts": 2}, NotCalled.TOO_MANY_ATTEMPTS),
        ({"attempts": 3}, NotCalled.TOO_MANY_ATTEMPTS),
    ],
)
def test_the_person_rules_hold_for_every_kind_of_call(
    change: dict[str, Any], refusal: NotCalled
) -> None:
    person = replace(WILLING, **change)
    assert refusal_of(person) is refusal
    assert may_dial(person, FREE, NOON) is refusal


def test_a_second_attempt_is_allowed() -> None:
    assert may_dial(replace(WILLING, attempts=1), FREE, NOON) is None


def test_a_phone_stays_silent_until_an_earlier_call_is_read() -> None:
    """The person may have asked in it not to be called again (SECURITY C5)."""
    being_read = replace(WILLING, earlier_call=EarlierCall.BEING_READ)
    waits = Wait("earlier_call_being_read", NOON + timedelta(minutes=5))
    assert may_dial(being_read, FREE, NOON) == waits
    unreadable = replace(WILLING, earlier_call=EarlierCall.UNREADABLE)
    assert may_dial(unreadable, FREE, NOON) is NotCalled.EARLIER_CALL_UNREAD
    # In the browser nobody's phone rings.
    assert refusal_of(being_read) is refusal_of(unreadable) is None


def test_no_call_passes_the_spend_cap() -> None:
    assert may_dial(WILLING, replace(FREE, is_over_cap=True), NOON) is NotCalled.SPEND_CAP


@pytest.mark.parametrize(
    "problem", [NotCalled.CALLS_OFF, NotCalled.NOT_DECLARED, NotCalled.NOT_SET_UP]
)
def test_a_phone_that_may_not_be_used_is_not(problem: NotCalled) -> None:
    assert may_dial(WILLING, replace(FREE, problem=problem), NOON) is problem


@pytest.mark.parametrize(
    ("at", "opens"),
    [
        ("2026-12-25T09:59:59", "2026-12-25T10:00"),
        ("2026-12-25T10:00:00", None),
        ("2026-12-25T18:59:59", None),
        ("2026-12-25T19:00:00", "2026-12-26T10:00"),
        ("2026-12-25T23:59:59", "2026-12-26T10:00"),
        ("2026-12-26T00:00:00", "2026-12-26T10:00"),
        ("2026-12-31T20:00:00", "2027-01-01T10:00"),
    ],
)
def test_outside_calling_hours_the_call_waits_for_ten(at: str, opens: str | None) -> None:
    now = datetime.fromisoformat(at).replace(tzinfo=IST).astimezone(UTC)
    until = datetime.fromisoformat(opens).replace(tzinfo=IST) if opens else None
    expected = Wait("outside_calling_hours", until) if until else None
    assert may_dial(WILLING, FREE, now) == expected


def test_a_refusal_is_not_put_off_until_morning() -> None:
    night = NOON.replace(hour=22)
    assert may_dial(replace(WILLING, has_consent=False), FREE, night) is NotCalled.NO_CONSENT


def test_only_a_few_phones_ring_at_once() -> None:
    assert may_dial(WILLING, replace(FREE, calls_now=MAX_AT_ONCE - 1), NOON) is None
    busy = may_dial(WILLING, replace(FREE, calls_now=MAX_AT_ONCE), NOON)
    assert busy == Wait("other_calls_first", NOON + timedelta(minutes=1))


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({}, None),
        ({"calls_enabled": False}, NotCalled.CALLS_OFF),
        ({"outbound_number_declared": False}, NotCalled.NOT_DECLARED),
        ({"sarvam_agents_api_key": None}, NotCalled.NOT_SET_UP),
        ({"sarvam_agent_version": None}, NotCalled.NOT_SET_UP),
        ({"sarvam_connection_id": None}, NotCalled.NOT_SET_UP),
        ({"sarvam_phone_number": None}, NotCalled.NOT_SET_UP),
        # The nonce of each call would travel in the open.
        ({"app_origin": "http://anueron.test"}, NotCalled.NOT_SET_UP),
    ],
)
def test_phone_calls_are_off_until_everything_is_in_place(
    settings: Settings, change: dict[str, object], problem: NotCalled | None
) -> None:
    changed = settings.model_copy(update=change)
    assert phone_problem(changed, may_reach_people=True) is problem


def test_a_business_without_permission_calls_nobody(settings: Settings) -> None:
    assert phone_problem(settings, may_reach_people=False) is NotCalled.NOT_ALLOWED


def test_a_fresh_install_calls_nobody() -> None:
    fields = Settings.model_fields
    assert fields["calls_enabled"].default is False
    assert fields["outbound_number_declared"].default is False

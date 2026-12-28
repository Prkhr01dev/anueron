"""How a call gets into the public demo and out of it again."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session as DbSession

from app.calls.models import Call, CallSource, CallState
from app.contacts.models import Consent
from app.core.config import Settings
from app.evidence.models import ValueStatus
from tests.api.conftest import ORIGIN, Audit, Headers
from tests.api.test_demo import CALLS, Desk, demo_app, desk, visitor
from tests.db.world import add_business, new_value, save, user

__all__ = ["demo_app", "desk", "visitor"]
Json = dict[str, Any]
AGREEMENT = {"agreed_on": "2026-12-20", "method": "Signed form"}
SHARE: Json = {"has_listened": True, "agreement": AGREEMENT}


@pytest.fixture
def staff(demo_app: FastAPI) -> Iterator[TestClient]:
    with TestClient(demo_app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as client:
        yield client


@pytest.fixture
def call(desk: Desk, db: DbSession) -> UUID:
    """Finished and recorded, but private, and nobody agreed to show it."""
    call, _ = desk.order()
    db.execute(update(Call).values(is_public_demo=False))
    db.delete(desk.consent)
    db.commit()
    return call


def sharing(call: UUID) -> str:
    return f"/api/v1/calls/{call}/public-demo"


def shown(visitor: TestClient) -> list[str]:
    return [each["id"] for each in visitor.get(CALLS).json()["items"]]


def test_a_shared_call_is_public_until_it_is_taken_back(
    call: UUID, staff: TestClient, visitor: TestClient, owner: Headers, db: DbSession, audit: Audit
) -> None:
    before = {"is_shared": False, "why_not": None, "has_agreed": False}
    assert staff.get(sharing(call), headers=owner).json() == before
    for _ in range(2):
        assert staff.put(sharing(call), headers=owner, json=SHARE).status_code == 204
    assert shown(visitor) == [str(call)]
    after = {"is_shared": True, "why_not": None, "has_agreed": True}
    assert staff.get(sharing(call), headers=owner).json() == after
    for _ in range(2):
        assert staff.delete(sharing(call), headers=owner).status_code == 204
    assert shown(visitor) == []
    assert staff.get(sharing(call), headers=owner).json() == before
    [consent] = db.scalars(select(Consent)).all()
    assert (consent.method, consent.withdrawn_at is None) == ("Signed form", False)
    assert audit() == [("call.shared", {}), ("call.unshared", {})]


def test_one_agreement_holds_for_all_calls_of_a_person(
    call: UUID, desk: Desk, staff: TestClient, visitor: TestClient, owner: Headers
) -> None:
    second = desk.call(is_public_demo=False)
    staff.put(sharing(call), headers=owner, json=SHARE)
    assert staff.put(sharing(second), headers=owner, json={"has_listened": True}).is_success
    assert set(shown(visitor)) == {str(call), str(second)}
    staff.delete(sharing(call), headers=owner)
    assert shown(visitor) == [str(second)]


@pytest.mark.parametrize(
    "body",
    [
        {"has_listened": True},
        {"has_listened": False, "agreement": AGREEMENT},
        {"agreement": AGREEMENT},
        SHARE | {"agreement": AGREEMENT | {"method": " "}},
        SHARE | {"agreement": AGREEMENT | {"method": "Call 9876543210"}},
        SHARE
        | {
            "agreement": AGREEMENT
            | {"agreed_on": (datetime.now(UTC) + timedelta(days=2)).date().isoformat()}
        },
    ],
    ids=["no-agreement", "not-heard", "heard-unsaid", "no-method", "phone-number", "future"],
)
def test_nothing_is_shared_without_listening_and_agreement(
    call: UUID, staff: TestClient, visitor: TestClient, owner: Headers, body: Json
) -> None:
    assert staff.put(sharing(call), headers=owner, json=body).status_code == 422
    assert shown(visitor) == []


@pytest.mark.parametrize(
    ("changes", "why_not"),
    [
        ({"contact_id": None, "source": CallSource.BROWSER}, "no_contact"),
        ({"state": CallState.PROCESSING}, "not_finished"),
        ({"erased_at": datetime.now(UTC), "recording_ms": None}, "erased"),
    ],
)
def test_some_calls_can_never_be_shared(
    call: UUID, staff: TestClient, owner: Headers, db: DbSession, changes: Json, why_not: str
) -> None:
    if "source" in changes:
        changes = changes | {"tester_id": save(db, user()).id}
    db.execute(update(Call).values(**changes))
    db.commit()
    assert staff.get(sharing(call), headers=owner).json()["why_not"] == why_not
    assert staff.put(sharing(call), headers=owner, json=SHARE).status_code == 409


def test_a_call_in_which_an_address_may_be_said_stays_private(
    desk: Desk, staff: TestClient, visitor: TestClient, owner: Headers, db: DbSession
) -> None:
    asked = {"key": "deliver_to", "type": "address", "ask": "Where should it go?"}
    spec = desk.spec | {"fields": [*desk.spec["fields"], asked]}
    call = desk.call(is_public_demo=False, playbook_spec=spec)
    # In another call nobody said one. That must not count for this call.
    unsaid = desk.call(playbook_spec=spec)
    save(db, new_value(unsaid, field_key="deliver_to", status=ValueStatus.NOT_STATED, value=None))
    marked = desk.call(playbook_spec=spec)
    assert shown(visitor) == [str(unsaid)]
    assert visitor.get(f"{CALLS}/{marked}").status_code == 404
    read = staff.get(sharing(call), headers=owner).json()
    assert read["why_not"] == "may_name_an_address"
    assert staff.put(sharing(call), headers=owner, json=SHARE).status_code == 409


def test_only_the_business_of_the_demo_can_share(
    call: UUID, api: TestClient, owner: Headers
) -> None:
    assert api.get(sharing(call), headers=owner).json()["why_not"] == "no_demo"
    assert api.put(sharing(call), headers=owner, json=SHARE).status_code == 409


def test_a_call_of_another_business_does_not_exist(
    desk: Desk, staff: TestClient, owner: Headers, db: DbSession, settings: Settings
) -> None:
    add_business(db)
    theirs = Desk(db, settings).call()
    db.commit()
    assert staff.get(sharing(theirs), headers=owner).status_code == 404
    assert staff.put(sharing(theirs), headers=owner, json=SHARE).status_code == 404
    assert staff.delete(sharing(theirs), headers=owner).status_code == 404

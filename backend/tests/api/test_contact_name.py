"""Staff give a caller a name."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session as DbSession

from app.contacts.models import Consent
from tests.api.conftest import Audit, Headers
from tests.db.world import build_world, contact, new_call, save

Json = dict[str, Any]


@pytest.fixture
def caller(sync_engine: Engine) -> tuple[str, str]:
    """Someone who called without a saved name, and that call."""
    with DbSession(sync_engine) as db, db.begin():
        world = build_world(db)
        person = save(db, contact(name=None)).id
        call = save(
            db, new_call(world.published, contact_id=person, playbook_spec={"name": "Orders"})
        ).id
    return str(person), str(call)


def test_a_name_shows_wherever_the_caller_does(
    api: TestClient, manager: Headers, caller: tuple[str, str], sync_engine: Engine, audit: Audit
) -> None:
    person, call = caller

    def consents() -> int:
        with DbSession(sync_engine) as db:
            return db.scalar(select(func.count()).select_from(Consent)) or 0

    before = consents()
    body = {"name": "  Asha Stores ", "seen_name": None}
    named = api.put(f"/api/v1/contacts/{person}/name", headers=manager, json=body)
    assert (named.status_code, named.json()["name"]) == (200, "Asha Stores")
    assert api.get(f"/api/v1/calls/{call}", headers=manager).json()["contact_name"] == "Asha Stores"
    assert consents() == before
    # The log says that it happened, never the name.
    assert ("contact.named", {"has_name": True}) in audit()


def test_an_outdated_page_is_refused_and_a_second_click_is_not(
    api: TestClient, manager: Headers, caller: tuple[str, str]
) -> None:
    path = f"/api/v1/contacts/{caller[0]}/name"

    def send(name: str | None, seen: str | None) -> int:
        body = {"name": name, "seen_name": seen}
        status: int = api.put(path, headers=manager, json=body).status_code
        return status

    assert [send("Asha", None), send("Asha", None), send("Meera", None)] == [200, 200, 409]
    assert [send("Meera", "Asha"), send(None, "Meera")] == [200, 200]


@pytest.mark.parametrize("name", ["", " ", "=1+1", "Asha 90000 00001", "x" * 121, "A\nB"])
def test_an_odd_name_is_refused(
    api: TestClient, manager: Headers, caller: tuple[str, str], name: str
) -> None:
    body: Json = {"name": name, "seen_name": None}
    path = f"/api/v1/contacts/{caller[0]}/name"
    assert api.put(path, headers=manager, json=body).status_code == 422

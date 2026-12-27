"""Everyone changes only their own profile, and only an owner renames the business."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.audit.models import AuditEvent
from app.identity.models import Business, User
from tests.api.conftest import Headers

SESSION = "/api/v1/session"
PROFILE = "/api/v1/session/profile"
BUSINESS = "/api/v1/business"


def test_a_person_sets_and_removes_only_their_own_name(
    api: TestClient, owner: Headers, manager: Headers
) -> None:
    assert api.get(SESSION, headers=manager).json()["name"] is None
    named = api.put(PROFILE, json={"name": "  आशा Verma "}, headers=manager)
    assert named.status_code == 204, named.text
    assert api.get(SESSION, headers=manager).json()["name"] == "आशा Verma"
    assert api.get(SESSION, headers=owner).json()["name"] is None
    team = {
        each["role"]: each["name"]
        for each in api.get("/api/v1/users", headers=owner).json()["items"]
    }
    assert team == {"owner": None, "manager": "आशा Verma"}
    assert api.put(PROFILE, json={"name": None}, headers=manager).status_code == 204
    assert api.get(SESSION, headers=manager).json()["name"] is None


def test_only_an_owner_renames_the_business(
    api: TestClient, owner: Headers, manager: Headers
) -> None:
    before = api.get(SESSION, headers=owner).json()["business_name"]
    assert api.put(BUSINESS, json={"name": "Taken Over"}, headers=manager).status_code == 403
    assert api.get(SESSION, headers=owner).json()["business_name"] == before
    assert api.put(BUSINESS, json={"name": "क्रिस्टल स्टोर"}, headers=owner).status_code == 204
    for person in (owner, manager):
        assert api.get(SESSION, headers=person).json()["business_name"] == "क्रिस्टल स्टोर"


@pytest.mark.parametrize("path", [PROFILE, BUSINESS])
@pytest.mark.parametrize("name", ["", "   ", "x" * 101, "two\nlines", "hidden\u202etext", 5])
def test_an_unfit_name_is_refused(api: TestClient, owner: Headers, path: str, name: object) -> None:
    assert api.put(path, json={"name": name}, headers=owner).status_code == 422


@pytest.mark.parametrize("path", [PROFILE, BUSINESS])
def test_nothing_else_can_be_changed_along_with_it(
    api: TestClient, owner: Headers, db: DbSession, path: str
) -> None:
    extra = {"name": "New", "role": "owner", "email": "x@example.test", "may_reach_people": True}
    before = set(db.execute(select(User.email, User.role)).tuples())
    allowed = db.scalars(select(Business.may_reach_people)).all()
    api.put(path, json=extra, headers=owner)
    db.rollback()
    assert set(db.execute(select(User.email, User.role)).tuples()) == before
    assert db.scalars(select(Business.may_reach_people)).all() == allowed


def test_another_site_cannot_change_them(api: TestClient, owner: Headers) -> None:
    for path in (PROFILE, BUSINESS):
        foreign = owner | {"Origin": "https://elsewhere.example"}
        assert api.put(path, json={"name": "New"}, headers=foreign).status_code == 403


def test_the_log_says_who_and_when_but_not_the_name(
    api: TestClient, owner: Headers, db: DbSession
) -> None:
    for _ in range(2):  # The second one changes nothing, so it is not logged.
        api.put(PROFILE, json={"name": "Asha Verma"}, headers=owner)
        api.put(BUSINESS, json={"name": "Asha Traders"}, headers=owner)
    events = [e for e in db.scalars(select(AuditEvent)) if "name" in e.action]
    assert sorted(event.action for event in events) == ["business.renamed", "user.name_changed"]
    assert "Asha" not in str([vars(event) for event in events])

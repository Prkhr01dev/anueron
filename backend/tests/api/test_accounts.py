import time
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session as DbSession

from app.core.roles import Role
from app.identity.models import User
from tests.api.conftest import ORIGIN, Audit, Headers, SignIn
from tests.db.world import save, user

INVITATIONS, SIGN_UP, USERS = "/api/v1/invitations", "/api/v1/sign-up", "/api/v1/users"
EMAIL, PASSWORD = "asha@example.test", "purple tractor 42"


def invite(api: TestClient, owner: Headers, **changes: str) -> tuple[str, str]:
    """An invitation's ID and token."""
    body = {"email": EMAIL, "role": "manager"} | changes
    response = api.post(INVITATIONS, headers=owner, json=body)
    assert response.status_code == 201, response.text
    prefix = f"{ORIGIN}/sign-up#token="
    link = response.json()["link"]
    assert link.startswith(prefix)
    return response.json()["id"], link.removeprefix(prefix)


def sign_up(api: TestClient, token: str, **extra: str) -> Response:
    response: Response = api.post(SIGN_UP, json={"token": token, "password": PASSWORD} | extra)
    api.cookies.clear()
    return response


def test_an_invited_person_signs_up_once(
    api: TestClient, owner: Headers, sync_engine: Engine, audit: Audit
) -> None:
    _, token = invite(api, owner, email="Asha@Example.test")
    accepted = sign_up(api, token)
    assert accepted.status_code == 204
    session = {"Cookie": accepted.headers["set-cookie"].partition(";")[0]}
    me = api.get("/api/v1/session", headers=session).json()
    assert (me["email"], me["role"]) == (EMAIL, "manager")
    assert api.get(INVITATIONS, headers=owner).json()["items"] == []

    assert sign_up(api, token).status_code == 422
    assert api.post(INVITATIONS, headers=owner, json={"email": EMAIL, "role": "owner"}).is_error
    with sync_engine.connect() as connection:
        saved = connection.execute(text("SELECT to_jsonb(i)::text FROM invitations i")).scalar_one()
    assert token not in saved
    assert EMAIL not in str(audit()) and token not in str(audit())


def test_every_unusable_link_gets_the_same_answer(
    api: TestClient, owner: Headers, sync_engine: Engine
) -> None:
    _, used = invite(api, owner, email="used@example.test")
    assert sign_up(api, used).status_code == 204
    _, replaced = invite(api, owner, email="replaced@example.test")
    invite(api, owner, email="replaced@example.test")
    revoked_id, revoked = invite(api, owner, email="revoked@example.test")
    assert api.delete(f"{INVITATIONS}/{revoked_id}", headers=owner).status_code == 204
    assert api.delete(f"{INVITATIONS}/{revoked_id}", headers=owner).status_code == 404
    expired_id, expired = invite(api, owner, email="expired@example.test")
    with sync_engine.begin() as connection:
        expire = text("UPDATE invitations SET expires_at = now() WHERE id = :id")
        connection.execute(expire, {"id": expired_id})

    answers = [sign_up(api, token) for token in (used, replaced, revoked, expired, "x")]
    assert {answer.status_code for answer in answers} == {422}
    assert len({answer.json()["error"]["message"] for answer in answers}) == 1
    # JSON can carry half a character, which has no bytes to hash.
    broken = b'{"token": "\\ud800", "password": "purple tractor 42"}'
    assert api.post(SIGN_UP, content=broken).status_code == 422
    listed = {item["email"] for item in api.get(INVITATIONS, headers=owner).json()["items"]}
    assert listed == {"replaced@example.test", "expired@example.test"}


def test_two_simultaneous_sign_ups_create_one_account(
    api: TestClient, owner: Headers, sync_engine: Engine
) -> None:
    _, token = invite(api, owner)
    body = {"token": token, "password": PASSWORD}
    with ThreadPoolExecutor(4) as pool:
        responses = list(pool.map(lambda _: api.post(SIGN_UP, json=body), range(4)))
    assert sorted(response.status_code for response in responses) == [204, 422, 422, 422]
    with DbSession(sync_engine) as session:
        assert len(session.scalars(select(User).where(User.email == EMAIL)).all()) == 1


@pytest.mark.parametrize("extra", [{"role": "owner"}, {"email": "other@example.test"}])
def test_sign_up_cannot_choose_who_to_be(
    api: TestClient, owner: Headers, extra: dict[str, str]
) -> None:
    _, token = invite(api, owner)
    assert sign_up(api, token, **extra).status_code == 422
    assert sign_up(api, token).status_code == 204


def test_nobody_can_be_invited_as_a_demo_user(api: TestClient, owner: Headers) -> None:
    response = api.post(INVITATIONS, headers=owner, json={"email": EMAIL, "role": "demo"})
    assert response.status_code == 422


@pytest.mark.parametrize(
    "password", ["short1234", "aaaaaaaabbbb", "my Anueron pass", "asha likes tractors", "x" * 129]
)
def test_weak_passwords_are_refused_and_the_link_still_works(
    api: TestClient, owner: Headers, password: str
) -> None:
    _, token = invite(api, owner)
    refused = sign_up(api, token, password=password)
    assert refused.status_code == 422
    assert password not in refused.text
    assert sign_up(api, token).status_code == 204


@pytest.mark.parametrize("change", [{"role": "manager"}, {"is_active": False}])
def test_changing_a_user_ends_their_sessions(
    api: TestClient, owner: Headers, manager: Headers, change: dict[str, object], audit: Audit
) -> None:
    user_id = api.get("/api/v1/session", headers=manager).json()["id"]
    promoted = api.patch(f"{USERS}/{user_id}", headers=owner, json={"role": "owner"})
    assert promoted.json()["role"] == "owner"
    assert api.get("/api/v1/session", headers=manager).status_code == 401
    assert api.patch(f"{USERS}/{user_id}", headers=owner, json=change).status_code == 200
    assert [action for action, _ in audit()] == ["user.changed"] * 2


@pytest.mark.parametrize("change", [{"role": "manager"}, {"is_active": False}])
def test_the_last_owner_stays(api: TestClient, owner: Headers, change: dict[str, object]) -> None:
    [me] = api.get(USERS, headers=owner).json()["items"]
    assert api.patch(f"{USERS}/{me['id']}", headers=owner, json=change).status_code == 409


def test_a_removed_owner_cannot_return_through_their_own_link(
    api: TestClient, owner: Headers, sync_engine: Engine
) -> None:
    _, token = invite(api, owner)
    me = api.get("/api/v1/session", headers=owner).json()["id"]
    with DbSession(sync_engine) as session, session.begin():
        save(session, user())
    assert api.patch(f"{USERS}/{me}", headers=owner, json={"is_active": False}).is_success
    assert sign_up(api, token).status_code == 422


def test_two_owners_cannot_remove_each_other_at_once(
    api: TestClient, sign_in: SignIn, sync_engine: Engine
) -> None:
    sessions = [sign_in(Role.OWNER) for _ in range(6)]
    mine = UUID(api.get("/api/v1/session", headers=sessions[0]).json()["id"])
    with DbSession(sync_engine) as session, session.begin():
        others = [save(session, user()).id for _ in range(5)]
    targets = [mine, *others]

    def demote(index: int) -> int:
        url = f"{USERS}/{targets[index]}"
        response = api.patch(url, headers=sessions[index], json={"role": "manager"})
        return int(response.status_code)

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(demote, range(6)))
    with DbSession(sync_engine) as session:
        assert len(session.scalars(select(User).where(User.role == Role.OWNER)).all()) >= 1


@pytest.mark.parametrize("request_kind", ["invite", "promote"])
def test_an_owner_removed_mid_request_cannot_grant_access(
    api: TestClient, owner: Headers, sync_engine: Engine, request_kind: str
) -> None:
    """The request passes the route's check, then waits here while its sender is removed."""
    me = UUID(api.get("/api/v1/session", headers=owner).json()["id"])
    with DbSession(sync_engine) as session, session.begin():
        save(session, user())
        friend = save(session, user(role=Role.MANAGER)).id

    def grant() -> Response:
        if request_kind == "invite":
            body = {"email": EMAIL, "role": "owner"}
            response: Response = api.post(INVITATIONS, headers=owner, json=body)
        else:
            response = api.patch(f"{USERS}/{friend}", headers=owner, json={"role": "owner"})
        return response

    # Only in this database: other tests may run on the same server.
    waiting = text(
        "SELECT count(*) FROM pg_stat_activity "
        "WHERE wait_event_type = 'Lock' AND datname = current_database()"
    )
    with ThreadPoolExecutor(1) as pool, sync_engine.connect() as watcher:
        with DbSession(sync_engine) as session, session.begin():
            session.get_one(User, me, with_for_update=True).is_active = False
            session.flush()
            granted = pool.submit(grant)
            deadline = time.monotonic() + 5
            while not watcher.execute(waiting).scalar_one() and time.monotonic() < deadline:
                watcher.rollback()
                time.sleep(0.01)
        assert granted.result().status_code == 403
    with DbSession(sync_engine) as session:
        assert session.get_one(User, friend).role is Role.MANAGER
        assert session.scalar(text("SELECT count(*) FROM invitations")) == 0

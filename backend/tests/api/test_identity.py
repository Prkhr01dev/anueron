from datetime import timedelta

import pytest
from argon2 import PasswordHasher
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session as DbSession

from app.core.limits import Limits
from app.core.rate_limit import RateLimiter
from app.core.roles import Role
from app.identity.models import User
from tests.api.conftest import Audit, Headers, SignIn
from tests.db.world import save

EMAIL = "owner@example.test"
PASSWORD = "correct horse battery"
SESSION = "/api/v1/session"


@pytest.fixture
def user(sync_engine: Engine) -> None:
    with DbSession(sync_engine) as session, session.begin():
        password_hash = PasswordHasher().hash(PASSWORD)
        save(session, User(email=EMAIL, password_hash=password_hash, role=Role.OWNER))


def log_in(api: TestClient, password: str = PASSWORD) -> Headers | None:
    """The headers of a new session, or None when the password was refused."""
    response = api.post(SESSION, json={"email": EMAIL, "password": password})
    api.cookies.clear()
    if response.status_code != 204:
        return None
    return {"Cookie": response.headers["set-cookie"].partition(";")[0]}


@pytest.mark.usefixtures("user")
def test_login_opens_a_session_that_logout_ends(api: TestClient, sync_engine: Engine) -> None:
    login = api.post(SESSION, json={"email": "Owner@Example.test", "password": PASSWORD})
    assert login.status_code == 204
    cookie = login.headers["set-cookie"]
    for attribute in ("HttpOnly", "Secure", "SameSite=lax", "Max-Age=43200"):
        assert attribute in cookie

    token = api.cookies["anueron_session"]
    with sync_engine.connect() as connection:
        stored = connection.execute(text("SELECT token_hash, password_hash FROM sessions, users"))
        token_hash, password_hash = stored.one()
    assert token.encode() not in bytes(token_hash)
    assert password_hash.startswith("$argon2id$")

    assert api.get(SESSION).json()["role"] == "owner"
    assert api.delete(SESSION).status_code == 204
    replay = api.get(SESSION, headers={"Cookie": f"anueron_session={token}"})
    assert replay.status_code == 401


@pytest.mark.usefixtures("user")
def test_unknown_email_and_wrong_password_look_the_same(api: TestClient) -> None:
    attempts = [
        api.post(SESSION, json={"email": email, "password": "wrong password"})
        for email in ("owner@example.test", "nobody@example.test")
    ]
    assert [attempt.status_code for attempt in attempts] == [401, 401]
    first, second = (attempt.json()["error"] for attempt in attempts)
    assert (first["code"], first["message"]) == (second["code"], second["message"])


@pytest.mark.usefixtures("user")
def test_sixth_login_attempt_is_refused_even_with_the_right_password(api: TestClient) -> None:
    for _ in range(5):
        api.post(SESSION, json={"email": "owner@example.test", "password": "wrong password"})
    sixth = api.post(SESSION, json={"email": "owner@example.test", "password": PASSWORD})
    assert sixth.status_code == 429
    assert sixth.json()["error"]["code"] == "rate_limited"


@pytest.mark.parametrize(
    "credentials",
    [
        '{"email": "a\\u0000@b.test", "password": "x"}',
        '{"email": "a@b.test", "password": "\\ud800"}',
    ],
)
def test_unstorable_characters_are_refused_clearly(api: TestClient, credentials: str) -> None:
    response = api.post(SESSION, content=credentials, headers={"Content-Type": "application/json"})
    assert response.status_code == 422


def test_expired_session_is_refused(api: TestClient, sign_in: SignIn) -> None:
    headers = sign_in(Role.OWNER, expires_in=timedelta(seconds=-1))
    assert api.get(SESSION, headers=headers).status_code == 401


def test_deactivated_user_loses_an_open_session(
    api: TestClient, sign_in: SignIn, sync_engine: Engine
) -> None:
    headers = sign_in(Role.OWNER)
    with sync_engine.begin() as connection:
        connection.execute(text("UPDATE users SET is_active = false"))
    assert api.get(SESSION, headers=headers).status_code == 401


@pytest.mark.usefixtures("user")
def test_one_account_is_protected_from_many_addresses(app: FastAPI, api: TestClient) -> None:
    limits: Limits = app.state.limits
    limits.login_by_ip = RateLimiter(100, 60)
    here = log_in(api)
    for _ in range(49):
        assert log_in(api, "wrong password") is None
    refused = api.post(SESSION, json={"email": EMAIL.upper(), "password": PASSWORD})
    assert refused.status_code == 429
    other = api.post(SESSION, json={"email": "other@example.test", "password": PASSWORD})
    assert other.status_code == 401
    # Someone already signed in can still change the password that is under attack.
    change = {"current_password": PASSWORD, "new_password": "purple tractor 42"}
    assert api.put(f"{SESSION}/password", headers=here, json=change).status_code == 204


@pytest.mark.usefixtures("user")
def test_changing_the_password_ends_every_other_session(api: TestClient, audit: Audit) -> None:
    here, elsewhere = log_in(api), log_in(api)
    change = {"current_password": "wrong password", "new_password": "purple tractor 42"}
    url = f"{SESSION}/password"
    assert api.put(url, headers=here, json=change).status_code == 422
    change["current_password"] = PASSWORD
    assert api.put(url, headers=here, json=change).status_code == 204

    assert api.get(SESSION, headers=here).status_code == 200
    assert api.get(SESSION, headers=elsewhere).status_code == 401
    assert log_in(api) is None
    assert log_in(api, "purple tractor 42")
    assert audit() == [("user.password_changed", {})]


@pytest.mark.usefixtures("user")
def test_signing_out_everywhere_ends_every_session(api: TestClient) -> None:
    here, elsewhere = log_in(api), log_in(api)
    assert api.delete(f"{SESSION}/all", headers=here).status_code == 204
    for headers in (here, elsewhere):
        assert api.get(SESSION, headers=headers).status_code == 401

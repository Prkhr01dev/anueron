"""A forgotten password: one link from the operator, for one person, once, within an hour."""

import asyncio
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session as DbSession

from app.core.deps import SessionFactory
from app.core.roles import Role
from app.identity.models import User
from app.identity.resets import create_reset_link
from tests.api.conftest import ORIGIN, Audit, Headers
from tests.db.world import build_other_business, save

RESET, SESSION, USERS = "/api/v1/password-reset", "/api/v1/session", "/api/v1/users"
EMAIL, OLD, NEW = "asha@example.test", "correct horse battery", "purple tractor 42"
NewLink = Callable[..., str]


@pytest.fixture
def asha(sync_engine: Engine) -> UUID:
    with DbSession(sync_engine) as session, session.begin():
        password_hash = PasswordHasher().hash(OLD)
        user = User(email=EMAIL, password_hash=password_hash, role=Role.MANAGER)
        return save(session, user).id


@pytest.fixture
def new_link(session_factory: SessionFactory) -> NewLink:
    """The token of a new link, made as the command does."""

    async def create(email: str) -> str:
        async with session_factory() as session:
            return await create_reset_link(session, ORIGIN, email)

    def token(email: str = EMAIL) -> str:
        return asyncio.run(create(email)).removeprefix(f"{ORIGIN}/reset-password#token=")

    return token


def reset(api: TestClient, token: str, password: str = NEW) -> Response:
    response: Response = api.post(RESET, json={"token": token, "password": password})
    api.cookies.clear()
    return response


def log_in(api: TestClient, password: str) -> Headers | None:
    response = api.post(SESSION, json={"email": EMAIL, "password": password})
    api.cookies.clear()
    return session_of(response) if response.is_success else None


def session_of(response: Response) -> Headers:
    return {"Cookie": response.headers["set-cookie"].partition(";")[0]}


def is_signed_in(api: TestClient, headers: Headers | None) -> bool:
    assert headers
    return bool(api.get(SESSION, headers=headers).is_success)


@pytest.mark.usefixtures("asha")
def test_a_reset_replaces_the_password_and_ends_every_old_session(
    api: TestClient, owner: Headers, new_link: NewLink, audit: Audit
) -> None:
    before = [log_in(api, OLD), log_in(api, OLD)]
    token = new_link()
    # Making a link changes nothing for the person yet.
    assert is_signed_in(api, before[0])
    done = reset(api, token)
    assert done.status_code == 204
    assert done.content == b""
    for attribute in ("HttpOnly", "Secure", "SameSite=lax"):
        assert attribute in done.headers["set-cookie"]

    assert not any(is_signed_in(api, headers) for headers in before)
    assert api.get(SESSION, headers=session_of(done)).json()["email"] == EMAIL
    assert is_signed_in(api, owner)
    assert log_in(api, OLD) is None
    assert log_in(api, NEW)
    assert audit() == [("user.password_reset_link_created", {}), ("user.password_reset", {})]


def test_every_unusable_link_gets_the_same_answer(
    api: TestClient, asha: UUID, new_link: NewLink, sync_engine: Engine
) -> None:
    def change(statement: str) -> None:
        with sync_engine.begin() as connection:
            connection.execute(text(statement), {"id": asha})

    replaced = new_link()
    used = new_link()
    answers = [reset(api, replaced)]
    assert reset(api, used).status_code == 204
    answers.append(reset(api, used, "another tractor 43"))
    expired = new_link()
    change("UPDATE password_resets SET expires_at = now() WHERE user_id = :id")
    answers.append(reset(api, expired, "another tractor 43"))
    deactivated = new_link()
    change("UPDATE users SET is_active = false WHERE id = :id")
    answers.append(reset(api, deactivated, "another tractor 43"))
    change("UPDATE users SET is_active = true WHERE id = :id")
    answers.append(reset(api, "x"))

    assert {answer.status_code for answer in answers} == {422}
    assert len({answer.json()["error"]["message"] for answer in answers}) == 1
    assert not any("set-cookie" in answer.headers for answer in answers)
    assert log_in(api, NEW)


def test_a_link_changes_only_its_own_person(
    api: TestClient, asha: UUID, new_link: NewLink, db: DbSession, sync_engine: Engine
) -> None:
    _, other = build_other_business(db)
    db.commit()

    def others() -> list[tuple[str, str]]:
        with sync_engine.connect() as connection:
            rows = connection.execute(
                text("SELECT email, password_hash FROM users WHERE id <> :id ORDER BY id"),
                {"id": asha},
            )
            return [(email, password_hash) for email, password_hash in rows]

    before = others()
    done = reset(api, new_link())
    assert api.get(SESSION, headers=session_of(done)).json()["id"] == str(asha)
    assert others() == before
    # The person of the other business keeps their session.
    assert is_signed_in(api, {"Cookie": f"anueron_session={other.owner}"})


@pytest.mark.usefixtures("asha")
def test_an_invitation_token_resets_nothing_and_a_reset_token_invites_nobody(
    api: TestClient, owner: Headers, new_link: NewLink
) -> None:
    body = {"email": "new@example.test", "role": "manager"}
    link = api.post("/api/v1/invitations", headers=owner, json=body).json()["link"]
    assert reset(api, link.partition("token=")[2]).status_code == 422
    sign_up = {"token": new_link(), "password": NEW}
    assert api.post("/api/v1/sign-up", json=sign_up).status_code == 422


@pytest.mark.usefixtures("asha")
def test_two_simultaneous_resets_set_one_password(api: TestClient, new_link: NewLink) -> None:
    token = new_link()
    passwords = [f"purple tractor {number}" for number in range(4)]
    with ThreadPoolExecutor(4) as pool:
        answers = list(
            pool.map(lambda new: api.post(RESET, json={"token": token, "password": new}), passwords)
        )
    api.cookies.clear()
    assert sorted(answer.status_code for answer in answers) == [204, 422, 422, 422]
    [winner] = [
        new for new, answer in zip(passwords, answers, strict=True) if answer.status_code == 204
    ]
    assert log_in(api, winner)


@pytest.mark.usefixtures("asha")
@pytest.mark.parametrize(
    "password", ["short1234", "aaaaaaaabbbb", "my Anueron pass", "asha likes tractors", "x" * 129]
)
def test_weak_passwords_are_refused_and_the_link_still_works(
    api: TestClient, new_link: NewLink, password: str
) -> None:
    token = new_link()
    refused = reset(api, token, password)
    assert refused.status_code == 422
    assert password not in refused.text
    assert token not in refused.text
    assert reset(api, token).status_code == 204


def test_changing_the_password_or_the_account_withdraws_an_open_link(
    api: TestClient, owner: Headers, asha: UUID, new_link: NewLink
) -> None:
    token = new_link()
    change = {"current_password": OLD, "new_password": NEW}
    mine = log_in(api, OLD)
    assert api.put(f"{SESSION}/password", headers=mine, json=change).is_success
    assert reset(api, token, "another tractor 43").status_code == 422

    token = new_link()
    for is_active in (False, True):
        body = {"is_active": is_active}
        assert api.patch(f"{USERS}/{asha}", headers=owner, json=body).is_success
    assert reset(api, token, "another tractor 43").status_code == 422


@pytest.mark.usefixtures("asha")
def test_guessing_links_is_limited(api: TestClient, new_link: NewLink) -> None:
    for _ in range(10):
        assert reset(api, "x").status_code == 422
    assert reset(api, new_link()).status_code == 429


@pytest.mark.usefixtures("asha")
def test_another_site_cannot_use_a_link(api: TestClient, new_link: NewLink) -> None:
    body = {"token": new_link(), "password": NEW}
    elsewhere = {"Origin": "https://elsewhere.test"}
    assert api.post(RESET, headers=elsewhere, json=body).status_code == 403


@pytest.mark.usefixtures("asha")
def test_neither_the_token_nor_the_password_is_logged(
    api: TestClient, new_link: NewLink, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("DEBUG")
    token = new_link()
    assert reset(api, token, "short1234").status_code == 422
    assert reset(api, token).status_code == 204
    assert token not in caplog.text
    assert NEW not in caplog.text

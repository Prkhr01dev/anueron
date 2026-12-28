"""Anyone may open a business when the operator allows it, and none can harm the others."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session as DbSession

from app.core import quotas
from app.core.config import Settings
from app.identity.models import Business, User
from app.models import Base
from tests.api.conftest import ORIGIN, VOICE_TOKEN, Headers
from tests.db.world import product, save

Json = dict[str, Any]
Join = Callable[..., tuple[int, Headers]]
OPEN = "/api/v1/sign-up/business"
SESSION = "/api/v1/session"
PASSWORD = "a long pass phrase"
ASHA: Json = {"business_name": "Asha Stores", "email": "asha@example.test", "password": PASSWORD}


@pytest.fixture
def is_open() -> bool:
    return True


@pytest.fixture
def settings(settings: Settings, is_open: bool) -> Settings:
    caps = {"daily_spend_cap_paise": 5_000, "business_spend_cap_paise": 2_500}
    return settings.model_copy(update={"sign_up_enabled": is_open, **caps})


@pytest.fixture
def join(api: TestClient, app: FastAPI) -> Join:
    """Signs up from a new address each time, unless the test gives one."""
    count = iter(range(1, 250))

    def sign_up(address: str | None = None, **changes: object) -> tuple[int, Headers]:
        source = (address or f"192.0.2.{next(count)}", 1)
        browser = TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}, client=source)
        # The same event loop, because the database connections belong to it.
        browser.portal = api.portal
        response = browser.post(OPEN, json=ASHA | changes)
        token = browser.cookies.get("anueron_session")
        return response.status_code, {"Cookie": f"anueron_session={token}"}

    return sign_up


def test_a_new_business_has_only_the_free_call(join: Join, api: TestClient) -> None:
    status, asha = join()
    assert status == 201
    assert api.get("/api/v1/plan", headers=asha).json()["kind"] == "free"


def businesses(db: DbSession) -> list[tuple[str, bool]]:
    db.rollback()
    rows = db.execute(select(Business.name, Business.may_reach_people).order_by(Business.id))
    return [(row.name, row.may_reach_people) for row in rows]


def test_a_stranger_opens_a_business_and_is_signed_in(api: TestClient, db: DbSession) -> None:
    response = api.post(
        OPEN, json=ASHA | {"email": " Asha@Example.test ", "business_name": " Asha Stores "}
    )
    assert response.status_code == 201
    assert "HttpOnly" in response.headers["set-cookie"]
    assert PASSWORD not in response.text
    me = api.get(SESSION).json()
    assert response.json() == me
    assert (me["email"], me["role"]) == ("asha@example.test", "owner")
    assert me["business_name"] == "Asha Stores"
    # Nobody has decided yet whether it may call or message anyone.
    assert ("Asha Stores", False) in businesses(db)


def test_a_new_business_starts_empty(api: TestClient, db: DbSession, join: Join) -> None:
    save(db, product(name="Not theirs"))
    db.commit()
    _, asha = join()
    for path in ("products", "contacts", "calls", "orders", "proposals", "invitations"):
        assert api.get(f"/api/v1/{path}", headers=asha).json()["items"] == []
    for path in ("playbooks", "phone-lines"):
        assert api.get(f"/api/v1/{path}", headers=asha).json() == []
    assert api.get("/api/v1/users", headers=asha).json()["total"] == 1


def test_opening_a_business_is_audited(api: TestClient, db: DbSession, audit: Any) -> None:  # noqa: ANN401
    api.post(OPEN, json=ASHA)
    assert audit() == [("business.signed_up", {})]


@pytest.mark.parametrize("is_open", [False])
def test_while_closed_nobody_can_sign_up(api: TestClient, db: DbSession) -> None:
    assert api.get(OPEN).json() == {"is_open": False}
    assert api.post(OPEN, json=ASHA).status_code == 403
    assert len(businesses(db)) == 1


def test_the_page_can_ask_if_sign_up_is_open(api: TestClient) -> None:
    assert api.get(OPEN).json() == {"is_open": True}


def test_it_is_closed_unless_switched_on() -> None:
    assert Settings.model_fields["sign_up_enabled"].default is False


@pytest.mark.parametrize(
    "change",
    [
        {"business_name": " "},
        {"business_name": "x" * 101},
        {"business_name": "Two\nlines"},
        {"email": "no address"},
        {"password": "short"},
        {"password": "asha is my name"},
        {"role": "owner"},
        {"may_reach_people": True},
    ],
)
def test_a_bad_form_is_refused(api: TestClient, db: DbSession, change: Json) -> None:
    assert api.post(OPEN, json=ASHA | change).status_code == 422
    assert len(businesses(db)) == 1


def test_an_email_in_use_opens_nothing(api: TestClient, db: DbSession, owner: Headers) -> None:
    assert owner
    response = api.post(OPEN, json=ASHA | {"email": "owner@example.test"})
    assert response.status_code == 409
    # It neither names the other business nor says more than it must.
    assert response.json()["error"]["message"] == (
        "This email cannot be used to sign up. If you have an account, sign in."
    )
    assert "set-cookie" not in response.headers
    assert len(businesses(db)) == 1


def test_of_two_sign_ups_with_one_email_one_wins(db: DbSession, join: Join) -> None:
    with ThreadPoolExecutor() as pool:
        answers = pool.map(lambda name: join(business_name=name)[0], ["First", "Second"])
        assert sorted(answers) == [201, 409]
    assert len(businesses(db)) == 2
    assert db.scalar(select(func.count(User.id)).where(User.email == ASHA["email"])) == 1


def test_one_address_can_open_only_a_few(join: Join) -> None:
    emails = [f"{number}@example.test" for number in range(4)]
    answers = [join("198.51.100.7", email=email)[0] for email in emails]
    assert answers == [201, 201, 201, 429]
    assert join("198.51.100.8", email=emails[3])[0] == 201


def test_a_whole_ipv6_network_counts_as_one_address(join: Join) -> None:
    answers = [
        join(f"2001:db8::{number}", email=f"{number}@example.test")[0] for number in range(1, 5)
    ]
    assert answers == [201, 201, 201, 429]
    assert join("2001:db8:0:1::1", email="4@example.test")[0] == 201


# Reaching people: phone lines, messages and phone calls.


def allow(db: DbSession, name: str, *, allowed: bool) -> None:
    db.execute(update(Business).where(Business.name == name).values(may_reach_people=allowed))
    db.commit()


@pytest.fixture
def inbound(api: TestClient, spec: Json) -> Callable[[Headers], Json]:
    def publish(headers: Headers) -> Json:
        body = spec | {"direction": "inbound"}
        created = api.post("/api/v1/playbooks", json=body, headers=headers).json()
        path = f"/api/v1/playbooks/{created['id']}/publish"
        seen = {"version": 1, "revision": 1}
        assert api.post(path, json=seen, headers=headers).status_code == 200
        return {"phone": "+919000000001", "playbook_id": created["id"]}

    return publish


def test_a_new_business_gets_a_phone_line_only_with_permission(
    api: TestClient, db: DbSession, join: Join, inbound: Callable[[Headers], Json]
) -> None:
    _, asha = join()
    line = inbound(asha)
    refused = api.put("/api/v1/phone-lines", json=line, headers=asha)
    assert refused.status_code == 403
    assert "not switched on" in refused.json()["error"]["message"]

    def answers() -> object:
        return api.post(
            "/api/v1/voice/on-start",
            json={"agent_phone_number": line["phone"]},
            headers={"Authorization": f"Bearer {VOICE_TOKEN}"},
        ).status_code

    assert answers() == 404
    allow(db, "Asha Stores", allowed=True)
    assert api.put("/api/v1/phone-lines", json=line, headers=asha).status_code == 204
    assert answers() == 200
    # Taking the permission back stops a line that already exists.
    allow(db, "Asha Stores", allowed=False)
    assert answers() == 404


def test_a_number_can_answer_for_one_business_only(
    api: TestClient,
    db: DbSession,
    join: Join,
    owner: Headers,
    inbound: Callable[[Headers], Json],
) -> None:
    assert api.put("/api/v1/phone-lines", json=inbound(owner), headers=owner).status_code == 204
    _, asha = join()
    allow(db, "Asha Stores", allowed=True)
    taken = api.put("/api/v1/phone-lines", json=inbound(asha), headers=asha)
    assert taken.status_code == 409
    assert "another business" in taken.json()["error"]["message"]
    assert len(api.get("/api/v1/phone-lines", headers=owner).json()) == 1


# What one business may store.


@pytest.fixture
def two_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(quotas, "MAX_ROWS", dict.fromkeys(quotas.MAX_ROWS, 2))


def import_products(api: TestClient, headers: Headers, *names: str) -> object:
    sheet = "\n".join(["name,aliases,unit,stock", *(f"{name},,packet,1" for name in names)])
    csv = headers | {"Content-Type": "text/csv"}
    return api.post("/api/v1/products/import", content=sheet, headers=csv).status_code


@pytest.mark.usefixtures("two_rows")
def test_a_business_can_fill_only_its_own_share(
    api: TestClient, join: Join, owner: Headers, db: DbSession
) -> None:
    _, asha = join()
    assert import_products(api, asha, "One", "Two", "Three") == 409
    assert import_products(api, asha, "One", "Two") == 200
    assert import_products(api, asha, "Three") == 409
    # Another business still has all of its share.
    assert import_products(api, owner, "Three") == 200


@pytest.mark.usefixtures("two_rows")
def test_two_requests_cannot_both_take_the_last_place(
    api: TestClient, owner: Headers, db: DbSession, spec: Json
) -> None:
    def create(key: str) -> int:
        body = spec | {"key": key}
        return int(api.post("/api/v1/playbooks", json=body, headers=owner).status_code)

    with ThreadPoolExecutor() as pool:
        assert sorted(pool.map(create, ["one", "two", "three", "four"])) == [201, 201, 409, 409]


@pytest.mark.usefixtures("two_rows")
def test_people_versions_and_contacts_have_a_limit_too(
    api: TestClient, owner: Headers, spec: Json
) -> None:
    def invite(name: str) -> object:
        body = {"email": f"{name}@example.test", "role": "manager"}
        return api.post("/api/v1/invitations", json=body, headers=owner).status_code

    assert [invite(name) for name in ("a", "b", "c")] == [201, 201, 409]

    sheet = "kind,phone\n" + "".join(f"shop,+91900000000{number}\n" for number in range(3))
    csv = owner | {"Content-Type": "text/csv"}
    full = api.post("/api/v1/contacts/import", content=sheet, headers=csv)
    assert (full.status_code, "at most 2 contacts" in full.text) == (409, True)

    created = api.post("/api/v1/playbooks", json=spec, headers=owner).json()
    playbook = f"/api/v1/playbooks/{created['id']}"
    answers = []
    for version in (1, 2):
        seen = {"version": version, "revision": 1}
        assert api.post(f"{playbook}/publish", json=seen, headers=owner).status_code == 200
        draft = api.put(f"{playbook}/draft", json=seen | {"spec": spec}, headers=owner)
        answers.append(draft.status_code)
    assert answers == [200, 409]


def test_every_limited_table_exists() -> None:
    assert set(quotas.MAX_ROWS) <= set(Base.metadata.tables)

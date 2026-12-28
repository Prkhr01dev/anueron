"""Two businesses on one deployment, seen through the API, the worker and the webhooks."""

import asyncio
import re
from collections.abc import Mapping
from io import BytesIO
from typing import Any
from uuid import UUID, uuid4
from zipfile import ZipFile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session as DbSession

from app.calls import ending
from app.calls.ending import settle_abandoned
from app.calls.models import Call, CallSource, CallState
from app.contacts.models import Contact
from app.core.deps import SessionFactory
from app.core.external import OutOfCredits
from app.identity.models import Invitation, User
from app.jobs.models import Job, JobStatus
from app.jobs.runner import JobKind, run_next
from app.models import Base
from app.notifications.models import Notification, NotificationStatus
from app.notifications.service import SEND_WHATSAPP
from app.worker import settle
from tests.api.conftest import VOICE_TOKEN, Headers
from tests.api.test_access import ALLOWED
from tests.db.world import (
    NOW,
    World,
    act_as,
    add_business,
    build_other_business,
    build_world,
    contact,
    product,
    save,
    suppression,
)

Json = dict[str, Any]
API = "/api/v1"
LOOKUP = f"{API}/voice/products/lookup"
AGENT = {"Authorization": f"Bearer {VOICE_TOKEN}"}
# These need more than a session. Each has its own test, here or in its own file.
WITHOUT_SESSION = re.compile(r"/(voice|webhooks|sign-up|password-reset|session|demo|quotes)\b")


@pytest.fixture
def other(db: DbSession) -> World:
    _, world = build_other_business(db)
    db.commit()
    return world


@pytest.fixture
def other_owner(other: World) -> Headers:
    return {"Cookie": f"anueron_session={other.owner}"}


@pytest.fixture
def ids(db: DbSession, other: World) -> Mapping[str, UUID]:
    """What stands in each path, taken from the other business."""
    db.execute(update(User).where(User.id == other.owner).values(email="other@example.test"))
    db.commit()
    call = db.get_one(Call, other.call)
    line, invited = (
        db.scalars(select(table.c.id).where(table.c.business_id == call.business_id)).one()
        for table in (Base.metadata.tables[name] for name in ("phone_lines", "invitations"))
    )
    return {
        "user_id": other.owner,
        "invitation_id": invited,
        "playbook_id": other.playbook,
        "contact_id": other.contact,
        "product_id": other.product,
        "proposal_id": other.ready,
        "order_id": other.order,
        "bill_id": other.bill,
        "call_id": other.call,
        "value_id": other.value,
        "line_id": line,
        "run_id": other.run,
        "chat_id": other.owner,
        "org": uuid4(),
        "workspace": uuid4(),
        "agent": uuid4(),
    }


def body_for(path: str, ids: Mapping[str, UUID], spec: Json) -> Json | None:
    """A valid body, so that only the ID can be what is refused."""
    seen = {"version": 1, "revision": 1}
    bodies: dict[str, Json | None] = {
        "/invitations/{invitation_id}": None,
        "/users/{user_id}": {"role": "manager"},
        "/playbooks/{playbook_id}/draft": seen | {"spec": spec},
        "/playbooks/{playbook_id}/publish": seen,
        "/calls/{call_id}/public-demo": {"has_listened": True},
        "/products/{product_id}/stock": {"added": 1, "seen_available": 0},
        "/products/{product_id}/price": {"price": "450", "seen_price_paise": None},
        "/orders/{order_id}/steps": {"stage": "ready", "seen_steps": 1},
        "/orders/{order_id}/dispatch": {
            "way": "collected",
            "supervisor": "Meera",
            "seen_dispatches": 0,
        },
        "/orders/{order_id}/bills": {
            "prices": [{"product_id": str(ids["product_id"]), "price": "10"}],
            "delivery": "0",
            "discount": "0",
            "seen_bills": 0,
        },
        "/contacts/{contact_id}/name": {"name": "Asha Stores", "seen_name": None},
        "/contacts/{contact_id}/suppress": None,
        "/contacts/{contact_id}/erasure": {"seen": "x"},
        "/runs/{run_id}/stop": None,
        "/assistant/chats/{chat_id}": None,
        "/proposals/{proposal_id}": {"version": 1, "payload": {}},
        "/proposals/{proposal_id}/approve": {"version": 1},
        "/proposals/{proposal_id}/decline": {"version": 1, "reason": "No"},
        "/phone-lines/{line_id}": None,
        "/phone-lines/{line_id}/manager": {"phone": "+919000000009"},
        "/phone-lines/{line_id}/playbook": {"playbook_id": str(ids["playbook_id"])},
        "/phone-lines": {"phone": "+919000000001", "playbook_id": str(ids["playbook_id"])},
        "/browser-calls": {"playbook_id": str(ids["playbook_id"]), "version": 1},
    }
    # A new write must be added here, so that it is tried too.
    return bodies[path.removeprefix(API)]


def routes(*, reading: bool, detail: bool) -> list[tuple[str, str]]:
    return [
        (method, path)
        for method, path in ALLOWED
        if (method == "GET") == reading
        and ("{" in path) == detail
        and not WITHOUT_SESSION.search(path)
    ]


# Only these writes name another row in the body. The rest add new rows of one's own.
NAMES_IN_BODY = [("PUT", f"{API}/phone-lines"), ("POST", f"{API}/browser-calls")]


def everything(db: DbSession, business_id: UUID) -> Json:
    db.rollback()
    return {
        name: db.execute(
            table.select()
            .where(table.c.business_id == business_id)
            .order_by(*table.primary_key.columns)
        ).all()
        for name, table in Base.metadata.tables.items()
        if name != "businesses"
    }


@pytest.fixture
def calling(app: FastAPI) -> None:
    """Calls must be switched on, or a refusal would only prove that they are not."""
    app.state.settings = app.state.settings.model_copy(
        update={"calls_enabled": True, "spend_cap_paise": 60_000}
    )
    app.state.voice_agents = object()


@pytest.mark.usefixtures("calling")
@pytest.mark.parametrize(
    ("method", "path"),
    [
        *routes(reading=True, detail=True),
        *routes(reading=False, detail=True),
        *NAMES_IN_BODY,
    ],
)
def test_an_id_of_another_business_answers_like_one_that_does_not_exist(
    api: TestClient,
    owner: Headers,
    db: DbSession,
    ids: Mapping[str, UUID],
    spec: Json,
    method: str,
    path: str,
) -> None:
    business_id = db.get_one(Call, ids["call_id"]).business_id
    before = everything(db, business_id)

    def answer(values: Mapping[str, UUID]) -> tuple[int, str]:
        url = re.sub(r"{(\w+)}", lambda name: str(values[name[1]]), path)
        body = None if method == "GET" else body_for(path, values, spec)
        response = api.request(method, url, headers=owner, json=body)
        return response.status_code, response.json()["error"]["message"]

    theirs = answer(ids)
    nobodys = answer({name: uuid4() for name in ids})
    assert theirs == nobodys
    # A playbook that cannot answer a number says 409, for unknown ones too.
    names_playbook = path.endswith(("/phone-lines", "/phone-lines/{line_id}/playbook"))
    assert theirs[0] == (409 if names_playbook else 404)
    assert everything(db, business_id) == before


@pytest.mark.usefixtures("other")
@pytest.mark.parametrize(("method", "path"), routes(reading=True, detail=False))
def test_lists_show_nothing_of_another_business(
    api: TestClient, owner: Headers, ids: Mapping[str, UUID], method: str, path: str
) -> None:
    days = {"from": "2026-12-01", "to": "2026-12-31"} if "/analytics" in path else None
    response = api.request(method, path, headers=owner, params=days)
    assert response.status_code == 200, response.text
    known = {str(value) for value in ids.values()} | {"other@example.test", "Other Traders"}
    if path.endswith(".xlsx"):
        with ZipFile(BytesIO(response.content)) as book:
            saved = "".join(book.read(name).decode() for name in book.namelist())
        assert not [value for value in known if value in saved]
        return
    assert not [value for value in known if value in response.text]
    body = response.json()
    if isinstance(body, dict) and "items" in body:
        # Whoever asks is on their own team.
        own = {"owner@example.test"} if path.endswith("/users") else set()
        assert {row.get("email") for row in body["items"]} == own


@pytest.mark.parametrize(
    "path",
    ["/users", "/invitations", "/phone-lines", "/products", "/contacts", "/playbooks"],
)
def test_the_same_lists_do_show_a_business_its_own(
    api: TestClient, other_owner: Headers, path: str
) -> None:
    body = api.get(f"{API}{path}", headers=other_owner).json()
    assert body["items"] if isinstance(body, dict) else body


def test_the_session_names_its_business(
    api: TestClient, owner: Headers, other_owner: Headers
) -> None:
    names = [
        api.get(f"{API}/session", headers=headers).json()["business_name"]
        for headers in (owner, other_owner, owner)
    ]
    assert names == ["Test Traders", "Other Traders", "Test Traders"]


def test_the_last_owner_of_each_business_stays(
    api: TestClient, owner: Headers, other_owner: Headers
) -> None:
    """An owner elsewhere is no reason to let the last one here go."""
    [me] = api.get(f"{API}/users", headers=owner).json()["items"]
    response = api.patch(f"{API}/users/{me['id']}", headers=owner, json={"is_active": False})
    assert response.status_code == 409
    assert len(api.get(f"{API}/users", headers=other_owner).json()["items"]) == 1


def test_an_opt_out_in_one_business_counts_in_all(
    api: TestClient, owner: Headers, db: DbSession
) -> None:
    phone = b"p" * 32
    mine = save(db, contact(phone_hash=phone)).id
    add_business(db)
    save(db, suppression(phone_hash=phone))
    db.commit()
    [shown] = api.get(f"{API}/contacts", headers=owner).json()["items"]
    assert (shown["id"], shown["is_suppressed"]) == (str(mine), True)


def test_the_day_of_an_opt_out_elsewhere_is_not_shown(
    api: TestClient, owner: Headers, other_owner: Headers, other: World, db: DbSession
) -> None:
    """Others see that a number is stopped, not when that happened."""
    phone = b"p" * 32
    mine = save(db, contact(phone_hash=phone)).id
    act_as(db, db.get_one(User, other.owner).business_id)
    theirs = save(db, contact(phone_hash=phone)).id
    save(db, suppression(phone_hash=phone, created_at=NOW))
    db.commit()

    def stopped_on_the_day(headers: Headers) -> list[str]:
        day = {"stopped_from": f"{NOW:%Y-%m-%d}", "stopped_to": f"{NOW:%Y-%m-%d}"}
        found = api.get(f"{API}/contacts", headers=headers, params=day)
        return [person["id"] for person in found.json()["items"]]

    assert stopped_on_the_day(owner) == []
    assert stopped_on_the_day(other_owner) == [str(theirs)]
    shown = api.get(f"{API}/contacts", headers=owner, params={"id": str(mine)}).json()["items"]
    assert [person["is_suppressed"] for person in shown] == [True]


def test_two_businesses_import_the_same_product(
    api: TestClient, owner: Headers, other_owner: Headers
) -> None:
    sheet = "name,aliases,unit,stock\nWashing powder,,packet,3\n"
    for headers in (owner, other_owner):
        report = api.post(
            f"{API}/products/import",
            headers=headers | {"Content-Type": "text/csv"},
            content=sheet,
        ).json()
        assert (report["valid_rows"], report["errors"]) == (1, [])


# Before a business is known.


def test_an_invited_person_joins_the_inviters_business(
    api: TestClient, other_owner: Headers
) -> None:
    link = api.post(
        f"{API}/invitations",
        headers=other_owner,
        json={"email": "new@example.test", "role": "manager"},
    ).json()["link"]
    joined = api.post(
        f"{API}/sign-up",
        json={"token": link.partition("token=")[2], "password": "a long pass phrase"},
    )
    assert joined.status_code == 204
    assert api.get(f"{API}/session").json()["business_name"] == "Other Traders"


def test_an_email_with_an_account_elsewhere_cannot_join(
    api: TestClient, owner: Headers, other: World, ids: Mapping[str, UUID], db: DbSession
) -> None:
    assert ids["user_id"] == other.owner
    invited = api.post(
        f"{API}/invitations",
        headers=owner,
        json={"email": "other@example.test", "role": "manager"},
    )
    # The inviter is not told.
    assert invited.status_code == 201
    token = invited.json()["link"].partition("token=")[2]
    refused = api.post(f"{API}/sign-up", json={"token": token, "password": "a long pass phrase"})
    assert refused.status_code == 409
    assert "already has an account" in refused.json()["error"]["message"]
    accepted = select(Invitation.accepted_at).where(Invitation.email == "other@example.test")
    assert db.scalars(accepted).all() == [None]


def test_the_agent_finds_products_only_of_the_business_it_names(
    api: TestClient, db: DbSession
) -> None:
    save(db, product(name="Rice"))
    other_id = add_business(db)
    save(db, product(name="Red rice"))
    db.commit()

    def look_up(**business: str) -> Any:  # noqa: ANN401
        return api.post(LOOKUP, headers=AGENT, json={"names": ["rice"]} | business)

    [found] = look_up(business=str(other_id)).json()
    assert [match["name"] for match in found["matches"]] == ["Red rice"]
    # With two of them, leaving it out is a doubt, and an unknown one is a mistake.
    assert look_up().status_code == look_up(business=str(uuid4())).status_code == 404
    assert look_up(business="everyone").status_code == 422


# The worker.


class Counts:
    """A job that notes which contacts it can see."""

    def __init__(self, sessions: SessionFactory) -> None:
        self.sessions = sessions
        self.seen: dict[UUID, list[UUID]] = {}

    async def __call__(self, subject_id: UUID) -> None:
        async with self.sessions() as session:
            self.seen[subject_id] = list(await session.scalars(select(Contact.id)))


def test_each_job_runs_inside_its_own_business(
    db: DbSession, session_factory: SessionFactory
) -> None:
    expected = {}
    for _ in range(3):
        add_business(db)
        mine = save(db, contact()).id
        save(db, Job(kind="count", subject_id=mine))
        expected[mine] = [mine]
    db.commit()
    work = Counts(session_factory)

    async def run_all() -> None:
        while await run_next(session_factory, {"count": JobKind(work, attempts=1)}):
            pass

    asyncio.run(run_all())
    assert work.seen == expected
    assert set(db.scalars(select(Job.status))) == {JobStatus.DONE}


def test_running_out_of_credit_pauses_only_that_business(
    db: DbSession, session_factory: SessionFactory
) -> None:
    ran = []

    async def work(subject_id: UUID) -> None:
        ran.append(subject_id)
        if subject_id == poor:
            raise OutOfCredits("business_spend_cap")

    add_business(db)
    poor = save(db, Job(kind="work", subject_id=uuid4())).subject_id
    save(db, Job(kind="work", subject_id=uuid4()))
    # The oldest is taken first, and the other waits with it.
    db.execute(update(Job).where(Job.subject_id == poor).values(run_after=NOW))
    add_business(db)
    rich = save(db, Job(kind="work", subject_id=uuid4())).subject_id
    db.commit()

    async def run_all() -> None:
        while await run_next(session_factory, {"work": JobKind(work, attempts=2, paid=True)}):
            pass

    asyncio.run(run_all())
    assert set(ran) == {poor, rich}


def test_one_business_that_cannot_be_settled_holds_up_no_other(
    db: DbSession, session_factory: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    build_world(db)
    build_other_business(db)
    abandoned = Call.source == CallSource.BROWSER
    db.execute(update(Call).where(abandoned).values(created_at=NOW, started_at=None))
    db.commit()

    tried = []

    async def fail_first(session: AsyncSession) -> None:
        tried.append(session)
        if len(tried) == 1:
            raise RuntimeError
        await settle_abandoned(session)

    monkeypatch.setattr(ending, "settle_abandoned", fail_first)
    asyncio.run(settle(session_factory))
    states = db.scalars(select(Call.state).where(abandoned)).all()
    assert states.count(CallState.CANCELLED) == 1


def test_open_ends_are_closed_in_every_business(
    db: DbSession, session_factory: SessionFactory
) -> None:
    worlds = [build_world(db), build_other_business(db)[1]]
    late = save(db, worlds[1].message()).id
    save(db, Job(kind=SEND_WHATSAPP, subject_id=late, status=JobStatus.FAILED, error="unexpected"))
    abandoned = Call.source == CallSource.BROWSER
    db.execute(update(Call).where(abandoned).values(created_at=NOW, started_at=None))
    db.commit()
    asyncio.run(settle(session_factory))
    db.expire_all()
    states = db.scalars(select(Call.state).where(abandoned)).all()
    assert states == [CallState.CANCELLED] * 2
    assert db.get_one(Notification, late).status == NotificationStatus.FAILED

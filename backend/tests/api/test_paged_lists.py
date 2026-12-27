"""The team, invitations, chats and who waits for a product, each a page at a time."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session as DbSession

from app.actions.models import ProposalStatus
from app.assistant.models import AssistantMessage
from app.contacts.models import ConsentPurpose
from app.core.ids import new_id
from app.core.roles import Role
from app.identity.models import User
from tests.api.conftest import Headers, SignIn
from tests.db.world import (
    add_business,
    build_world,
    consent,
    contact,
    invitation,
    new_call,
    new_proposal,
    product,
    save,
    user,
)

ROWS = 5


@dataclass(frozen=True)
class List:
    path: str
    names: str
    """The field that tells the rows apart."""
    mine: Sequence[UUID]
    """In the order in which the list shows them."""
    theirs: Sequence[UUID]
    """The cursors of another business, made between mine."""
    total: int | None = None


def in_order(count: int) -> list[UUID]:
    # IDs made within one millisecond come in any order.
    return sorted(new_id() for _ in range(count))


def message(
    user_id: UUID, chat_id: UUID, message_id: UUID, text: str = "hello"
) -> AssistantMessage:
    return AssistantMessage(
        id=message_id,
        user_id=user_id,
        chat_id=chat_id,
        text=text,
        file=None,
        reply="",
        outline="",
        cards=[],
        suggestions=[],
        phones_encrypted=[],
        phones_hash=[],
        prompt_version="test",
    )


def team(db: DbSession, me: UUID) -> List:
    ids = in_order(2 * ROWS)
    for each in ids[::2]:
        save(db, user(id=each))
    mine = [*ids[::2], me]
    add_business(db)
    for each in ids[1::2]:
        save(db, user(id=each))
    return List("/users", "id", sorted(mine, reverse=True), ids[1::2], total=ROWS + 1)


def invited(db: DbSession, _: UUID) -> List:
    ids = in_order(2 * ROWS)
    save(db, invitation(email="revoked@example.test", revoked_at=func.now()))
    for each in ids[::2]:
        save(db, invitation(id=each, email=f"{each}@example.test"))
    add_business(db)
    for each in ids[1::2]:
        save(db, invitation(id=each, email=f"{each}@example.test"))
    return List("/invitations", "id", ids[::2][::-1], ids[1::2], total=ROWS)


def chats(db: DbSession, me: UUID) -> List:
    """Each has two messages. The chats are begun in one order and used last in the other."""
    ids, chat = in_order(3 * ROWS), in_order(ROWS)
    begun, used = ids[:ROWS], ids[ROWS:]
    for number in range(ROWS):
        save(db, message(me, chat[number], begun[number], f"chat {number}"))
        save(db, message(me, chat[number], used[2 * (ROWS - 1 - number)], "and then"))
    add_business(db)
    other = save(db, user()).id
    for each in used[1::2]:
        save(db, message(other, new_id(), each))
    return List("/assistant/chats", "id", chat, used[1::2])


def waiting(db: DbSession, _: UUID) -> List:
    """The oldest first, because they have waited longest."""
    ids = in_order(2 * ROWS)
    shawl = _asked_for(db, ids[::2])
    add_business(db)
    _asked_for(db, ids[1::2])
    return List(f"/products/{shawl}/waiting", "proposal_id", ids[::2], ids[1::2])


def _asked_for(db: DbSession, ids: Sequence[UUID]) -> UUID:
    key = ids[0].bytes * 2
    version = build_world(db, ticket_hash=key, line_hash=key, event_key=str(ids[0])).published
    shawl = save(db, product(name="Wool shawl")).id
    payload = {"items": [{"product_id": str(shawl), "quantity": 2}]}
    for each in ids:
        person = save(db, contact(name=str(each), phone_hash=each.bytes * 2)).id
        save(db, consent(person, purpose=ConsentPurpose.AI_CALL))
        call = save(db, new_call(version, contact_id=person)).id
        changes = {"id": each, "original_payload": payload, "payload": payload}
        save(db, new_proposal(call, ProposalStatus.READY, **changes))
    return shawl


@pytest.fixture(params=[team, invited, chats, waiting], ids=lambda build: build.__name__)
def listed(request: pytest.FixtureRequest, owner: Headers, sync_engine: Engine) -> List:
    assert owner
    build: Callable[[DbSession, UUID], List] = request.param
    with DbSession(sync_engine) as db, db.begin():
        me = db.scalars(select(User.id).where(User.email == "owner@example.test")).one()
        return build(db, me)


@pytest.mark.parametrize("limit", [1, 2, 5, 100])
def test_every_row_is_on_one_page_in_its_order(
    api: TestClient, owner: Headers, listed: List, limit: int
) -> None:
    seen: list[str] = []
    before: str | None = None
    while before or not seen:
        query = {"limit": str(limit)} | ({"before": before} if before else {})
        response = api.get(f"/api/v1{listed.path}", headers=owner, params=query)
        assert response.status_code == 200, response.text
        page = response.json()
        # No empty page follows an exactly full one.
        assert 0 < len(page["items"]) <= limit
        assert page.get("total") == listed.total
        seen += [row[listed.names] for row in page["items"]]
        before = page["next_before"]
    assert seen == [str(each) for each in listed.mine]


def test_a_cursor_of_another_business_shows_nothing_of_it(
    api: TestClient, owner: Headers, listed: List
) -> None:
    mine = [str(each) for each in listed.mine]
    for cursor in listed.theirs:
        query = {"before": str(cursor)}
        page = api.get(f"/api/v1{listed.path}", headers=owner, params=query).json()
        rows = [row[listed.names] for row in page["items"]]
        # Only a place in one's own list: the rest of it, from there on.
        assert rows == mine[len(mine) - len(rows) :]


def test_who_may_turn_the_pages(
    api: TestClient, manager: Headers, sign_in: SignIn, listed: List
) -> None:
    url, query = f"/api/v1{listed.path}", {"before": str(listed.mine[0])}
    is_for_owners = listed.path in ("/users", "/invitations")
    allowed = api.get(url, headers=manager, params=query).status_code
    assert allowed == (403 if is_for_owners else 200)
    assert api.get(url, headers=sign_in(Role.DEMO), params=query).status_code == 403
    assert api.get(url, params=query).status_code == 401


def test_a_chat_is_named_by_its_first_message_and_only_its_own_person_sees_it(
    api: TestClient, owner: Headers, manager: Headers, sync_engine: Engine
) -> None:
    with DbSession(sync_engine) as db, db.begin():
        me = db.scalars(select(User.id).where(User.email == "owner@example.test")).one()
        chats(db, me)
    path = "/api/v1/assistant/chats"
    titles = [row["title"] for row in api.get(path, headers=owner).json()["items"]]
    assert titles == [f"chat {number}" for number in range(ROWS)]
    assert api.get(path, headers=manager).json() == {"items": [], "next_before": None}


def test_everyone_who_may_be_called_back_is_counted_once(
    api: TestClient, manager: Headers, sync_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    with DbSession(sync_engine) as db, db.begin():
        version = build_world(db).published
        shawl = save(db, product(name="Wool shawl")).id
        payload = {"items": [{"product_id": str(shawl), "quantity": 2}]}
        for name, agreed, times in (("Asha", True, 3), ("Ravi", True, 1), ("No", False, 1)):
            person = save(db, contact(name=name, phone_hash=name.encode().ljust(32))).id
            if agreed:
                save(db, consent(person, purpose=ConsentPurpose.AI_CALL))
            for _ in range(times):
                call = save(db, new_call(version, contact_id=person)).id
                changes = {"original_payload": payload, "payload": payload}
                save(db, new_proposal(call, ProposalStatus.READY, **changes))
    url = f"/api/v1/products/{shawl}/waiting/people"

    def read() -> tuple[int, set[str]]:
        body = api.get(url, headers=manager).json()
        return body["count"], {person["name"] for person in body["items"]}

    assert read() == (2, {"Asha", "Ravi"})
    # More than one run takes: the count still says how many there are.
    monkeypatch.setattr("app.commerce.repository.MOST_IN_RUN", 1)
    count, names = read()
    assert (count, len(names)) == (2, 1)

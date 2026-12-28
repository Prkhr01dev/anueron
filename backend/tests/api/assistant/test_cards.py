"""Each request becomes a card that names real records, or a question. Nothing else changes."""

from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session as DbSession

from app.actions.models import ProposalStatus
from app.calls.models import CallSource, CallState, Direction, Run, RunPerson
from app.contacts.models import Contact
from app.models import Base
from app.playbooks.models import PlaybookVersion
from tests.api.assistant.conftest import ASHA_PHONE, Say, Shop, asked
from tests.api.conftest import Headers
from tests.db.world import new_call, save
from tests.fake_sarvam import FakeSarvam
from tests.sample_chat import choice, draft, lookup

Json = dict[str, Any]
READ_ONLY_TABLES = Base.metadata.tables.keys() - {"assistant_messages", "usage_events"}


@pytest.fixture
def run(shop: Shop) -> UUID:
    return new_run(shop)


def new_run(shop: Shop, name: str = "Asha Stores") -> UUID:
    db: DbSession = shop.db
    version = db.query(PlaybookVersion).filter_by(playbook_id=shop.restock).one()
    launched = save(
        db, Run(playbook_version_id=version.id, launched_by=shop.staff, source=CallSource.PHONE)
    )
    person = save(db, RunPerson(run_id=launched.id, contact_id=shop.contact(name)))
    call = new_call(
        version.id,
        run_id=launched.id,
        contact_id=person.contact_id,
        attempt=1,
        source=CallSource.PHONE,
        direction=Direction.OUTBOUND,
        state=CallState.QUEUED,
        started_at=None,
    )
    save(db, call)
    db.commit()
    return launched.id


def only_card(reply: Json) -> Json:
    [card] = reply["cards"]
    assert isinstance(card, dict)
    return card


CALLS = {"playbook": "b2", "language": "english"}


@pytest.mark.parametrize(
    ("who", "audience"),
    [
        ({"everyone": True}, {"everyone": True, "kind": None}),
        ({"kind": "shop"}, {"everyone": False, "kind": "shop"}),
    ],
)
def test_a_call_plan_names_whom_to_call(shop: Shop, say: Say, who: Json, audience: Json) -> None:
    card = only_card(say("sabko restock call karo", choice("plan_calls", **CALLS, **who)))
    assert card["type"] == "call_plan"
    assert card["playbook_id"] == str(shop.restock)
    assert card["audience"] == audience | {"q": None, "contact_ids": []}
    assert card["message"] is None


def test_a_named_person_becomes_their_contact(shop: Shop, say: Say) -> None:
    plan = choice("plan_calls", **CALLS, people=["asha stores"], message="We open at 9 now.")
    card = only_card(say("Restock: only Asha Stores. Say: We open at 9 now.", plan))
    assert card["title"] == "Call Asha Stores with Restock calls"
    assert card["audience"]["contact_ids"] == [str(shop.contact("Asha Stores"))]
    assert card["message"] == "We open at 9 now."


def test_a_person_can_be_named_by_their_whole_number(
    shop: Shop, sarvam: FakeSarvam, say: Say
) -> None:
    plan = choice("plan_calls", **CALLS, people=["[P1]"])
    card = only_card(say(f"Restock call to {ASHA_PHONE}", plan))
    assert card["audience"]["contact_ids"] == [str(shop.contact("Asha Stores"))]
    # The same last digits on another number are another person.
    reply = say("Restock call to 98111 43210", plan | {"people": ["[P2]"]})
    assert reply["cards"] == []
    assert "98111 43210" in reply["text"]


@pytest.mark.parametrize(
    ("people", "said", "suggested"),
    [
        (["Asha"], "More than one contact matches", ["Asha Stores", "Asha Traders"]),
        (["Ramesh"], "I found no contact called “Ramesh”", []),
    ],
)
def test_an_unclear_person_becomes_a_question(
    shop: Shop, say: Say, people: list[str], said: str, suggested: list[str]
) -> None:
    reply = say(f"Restock call to {people[0]}", choice("plan_calls", **CALLS, people=people))
    assert reply["cards"] == []
    assert reply["text"].startswith(said)
    assert sorted(reply["suggestions"]) == suggested


def test_nobody_is_left_out_silently(shop: Shop, say: Say) -> None:
    plan = choice("plan_calls", **CALLS, everyone=True, left_out=["Asha Stores"])
    reply = say("Restock calls to all but Asha Stores", plan)
    assert [card["type"] for card in reply["cards"]] == ["open"]
    assert reply["text"].startswith("I cannot choose everyone except someone")


def test_whom_to_call_is_asked_and_never_assumed(shop: Shop, say: Say) -> None:
    reply = say("Restock calls karo", choice("plan_calls", language="hinglish", playbook="b2"))
    assert reply["cards"] == []
    assert reply["suggestions"] == ["Sabko", "Saari shops", "Saare customers"]


@pytest.mark.parametrize("picked", ["b1", "b9", ""])
def test_the_models_own_pick_of_a_playbook_does_not_count(
    shop: Shop, say: Say, picked: str
) -> None:
    reply = say("Publish my playbook", choice("publish_playbook", playbook=picked))
    assert reply["cards"] == []
    assert reply["text"] == "Which playbook do you mean?"
    assert reply["suggestions"] == ["Order desk", "Restock calls"]


def test_a_draft_is_offered_for_publishing_with_the_version_seen(
    api: TestClient, owner: Headers, say: Say, spec: Json
) -> None:
    playbook = api.post("/api/v1/playbooks", json=spec, headers=owner).json()["id"]
    card = only_card(say("make it live", choice("publish_playbook", playbook="b1")))
    assert card == {
        "type": "publish",
        "title": "Publish Visit booking, version 1",
        "playbook_id": playbook,
        "version": 1,
        "revision": 1,
    }
    # Calls need a published version, so that comes first.
    reply = say("call everyone", choice("plan_calls", playbook="b1", everyone=True))
    assert only_card(reply)["type"] == "publish"
    assert "must be published before" in reply["text"]
    seen = {"version": card["version"], "revision": card["revision"]}
    api.post(f"/api/v1/playbooks/{playbook}/publish", json=seen, headers=owner)
    reply = say("publish it", choice("publish_playbook", playbook="b1"))
    assert (reply["cards"], "already live" in reply["text"]) == ([], True)


def test_only_clear_requests_are_offered_for_approval(shop: Shop, say: Say) -> None:
    ready = shop.request("Asha Stores")
    unclear = shop.request("Asha Traders", ProposalStatus.NEEDS_REVIEW)
    everyone = {"everyone": True}
    reply = say("approve all", choice("review_requests", decision="approve", **everyone))
    card = only_card(reply)
    assert (card["proposal_ids"], card["decision"]) == ([str(ready)], "approve")
    assert card["title"].startswith("Approve Asha Stores: Washing powder 1 kg")
    assert "nothing has happened yet" in reply["text"]
    assert "Some requests are not included" in reply["text"]
    card = only_card(say("decline all", choice("review_requests", decision="decline", **everyone)))
    assert set(card["proposal_ids"]) == {str(ready), str(unclear)}


def test_a_name_written_in_full_is_found_when_the_model_misses_it(shop: Shop, say: Say) -> None:
    wanted = shop.request("Asha Stores")
    shop.request("Asha Traders")
    approve = choice("review_requests", decision="approve")
    [card] = say("asha stores ka order approve kar do", approve)["cards"]
    assert card["proposal_ids"] == [str(wanted)]
    assert say("Asha ka order approve kar do", approve)["cards"] == []


def test_whose_request_is_meant_is_asked(shop: Shop, say: Say) -> None:
    shop.request("Asha Stores")
    shop.request("Asha Traders")
    reply = say("approve the order", choice("review_requests", decision="approve"))
    assert reply["cards"] == []
    assert set(reply["suggestions"]) == {"Asha Stores", "Asha Traders", "All of them"}


def test_a_contact_without_a_name_never_stands_for_another(shop: Shop, say: Say) -> None:
    mine, theirs = shop.request("Asha Stores"), shop.request("Asha Traders")
    for contact in shop.db.scalars(select(Contact).where(Contact.name.startswith("Asha"))):
        contact.name = None
    shop.db.commit()
    decide = choice("review_requests", decision="approve", people=["[P1]"])
    card = only_card(say(f"approve the request from {ASHA_PHONE}", decide))
    assert card["proposal_ids"] == [str(mine)]
    assert str(theirs) not in card["proposal_ids"]


def test_a_run_is_stopped_only_when_it_is_the_one_meant(shop: Shop, run: UUID, say: Say) -> None:
    stop = choice("stop_run", run="c1")
    assert only_card(say("stop the calls", stop))["run_id"] == str(run)
    newest = new_run(shop, "Asha Traders")
    reply = say("stop the calls", stop)
    assert (reply["cards"], len(reply["suggestions"])) == ([], 2)
    assert only_card(say(reply["suggestions"][0], stop))["run_id"] == str(newest)


def test_a_file_comes_with_its_import_card(shop: Shop, sarvam: FakeSarvam, say: Say) -> None:
    file = {
        "name": "Asha private.xlsx",
        "kind": "contacts",
        "rows": 48,
        "columns": ["नाम", "98765 43210"],
    }
    plan = choice("plan_calls", playbook="b2", everyone=True)
    reply = say("Restock: call these people", plan, file=file)
    assert only_card(reply)["type"] == "upload"
    assert "The file has 48 rows" in reply["text"]
    [data] = asked(sarvam)
    assert data["attached_file"] == {
        "kind": "contacts",
        "rows": 48,
        "untrusted_column_names": ["नाम", "[P1]"],
    }


def test_a_screen_or_file_gets_only_the_filters_it_has(shop: Shop, say: Say) -> None:
    filters = {"period": "one_day", "day": "2026-12-20", "search": "Asha", "kind": "shop"}
    card = only_card(say("show", choice("open_screen", screen="orders", **filters)))
    assert card["title"] == "Open Orders (20 December 2026, “Asha”)"
    assert card["filters"] == {"date": "2026-12-20", "playbook": None, "kind": None, "q": "Asha"}
    card = only_card(say("excel", choice("export", file="contacts", **filters)))
    assert card["filters"] == {"date": None, "playbook": None, "kind": "shop", "q": "Asha"}


EVERY_INTENT = [
    [choice("draft_playbook"), draft()],
    [choice("change_playbook", playbook="b2"), draft()],
    [choice("publish_playbook", playbook="b2")],
    [choice("test_call", playbook="b2")],
    [choice("plan_calls", playbook="b2", everyone=True)],
    [choice("stop_run", run="c1")],
    [choice("upload", file="contacts")],
    [choice("review_requests", decision="approve", everyone=True)],
    [choice("review_requests", decision="decline", everyone=True)],
    [choice("stop_contacting", people=["Asha Stores"])],
    [choice("invite", role="manager")],
    [choice("open_screen", screen="calls")],
    [choice("export", file="results")],
    [choice("explain", reply="Tell me what you need.")],
    [choice("ask", reply="What should the calls ask?")],
    [choice("refuse", refusal="money")],
    *(
        [
            choice("look_up", lookups=[lookup(tool, name="Asha")]),
            {"is_answered": True, "reply": "No.", "suggestions": []},
        ]
        for tool in (
            "call_totals",
            "open_approvals",
            "recent_orders",
            "product_stock",
            "contact_totals",
            "find_contact",
            "playbooks",
            "findings",
        )
    ),
]


def contents(engine: Engine) -> dict[str, list[str]]:
    with engine.connect() as connection:
        return {
            table: sorted(connection.scalars(text(f"SELECT t::text FROM {table} t")))  # noqa: S608
            for table in READ_ONLY_TABLES
        }


def test_no_intent_changes_anything_but_the_conversation(
    shop: Shop, run: UUID, say: Say, sync_engine: Engine
) -> None:
    shop.request("Asha Stores")
    before = contents(sync_engine)
    seen = {answers[0]["intent"] for answers in EVERY_INTENT}
    assert len(seen) == 16
    for answers in EVERY_INTENT:
        say("restock", *answers)
    assert contents(sync_engine) == before


@pytest.mark.parametrize(
    "answer",
    [
        choice("draft_playbook"),
        choice("change_playbook", playbook="b2"),
        choice("publish_playbook", playbook="b2"),
        choice("plan_calls", playbook="b2", everyone=True),
        choice("stop_run", run="c1"),
        choice("upload", file="contacts"),
        choice("invite", role="owner"),
    ],
    ids=lambda answer: str(answer["intent"]),
)
def test_a_manager_is_told_who_can_do_it(
    shop: Shop, run: UUID, say: Say, manager: Headers, sarvam: FakeSarvam, answer: Json
) -> None:
    file = {"name": "a.csv", "kind": "contacts", "rows": 1, "columns": ["name"]}
    reply = say("restock", answer, headers=manager, file=file)
    assert reply["cards"] == []
    assert reply["text"].startswith("Only an owner can do this")
    assert len(asked(sarvam)) == 1


def test_a_manager_gets_the_cards_they_can_use(shop: Shop, say: Say, manager: Headers) -> None:
    mine = shop.request("Asha Stores")
    shop.request("Asha Traders", approve="owner")
    approve = choice("review_requests", decision="approve", everyone=True)
    reply = say("approve all", approve, headers=manager)
    assert only_card(reply)["proposal_ids"] == [str(mine)]
    stop = choice("stop_contacting", people=["Asha Stores"])
    card = only_card(say("never call Asha Stores", stop, headers=manager))
    assert card["contact_ids"] == [str(shop.contact("Asha Stores"))]

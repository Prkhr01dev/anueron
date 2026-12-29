from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.playbooks.drafting import spoken
from tests.api.assistant.conftest import Say, Shop, asked
from tests.api.conftest import Headers
from tests.fake_sarvam import FakeSarvam
from tests.sample_chat import choice, draft

Json = dict[str, Any]
SCORE = {
    "key": "Cleaning Score",
    "ask": "How well does it clean, from 1 to 5?",
    "type": "number",
    "required": True,
    "options": [],
    "lowest": 1,
    "highest": 5,
    "then": "nothing",
}


@pytest.mark.parametrize(
    ("text", "language", "start"),
    [
        ("दुकानों को फ़ोन करके ऑर्डर लेना है", "hindi", "प्लेबुक का ड्राफ़्ट नीचे है"),
        ("dukaan walon ko phone karke order lena hai", "hinglish", "Playbook ka draft neeche hai"),
        ("Call my shops and take repeat orders", "english", "Here's the playbook draft"),
    ],
)
def test_a_description_becomes_a_draft_that_can_be_saved(
    api: TestClient, owner: Headers, say: Say, text: str, language: str, start: str
) -> None:
    reply = say(text, choice("draft_playbook", language=language), draft())
    assert reply["text"].startswith(start)
    assert reply["text"].endswith("क्या दुकान से तारीख भी पूछनी है?")
    [card] = reply["cards"]
    assert (card["type"], card["playbook_id"], card["based_on"]) == ("playbook_draft", None, None)
    # Nothing was saved. The page saves it with the normal route, which checks it again.
    assert api.get("/api/v1/playbooks", headers=owner).json() == []
    saved = api.post("/api/v1/playbooks", json=card["spec"], headers=owner)
    assert saved.status_code == 201, saved.text


def test_code_writes_what_the_model_must_not_choose(say: Say) -> None:
    reply = say("Take orders", choice("draft_playbook"), draft())
    spec = reply["cards"][0]["spec"]
    assert spec["business_name"] == "Test Traders"
    assert spec["actions"] == [{"use": "create_order", "from": "items", "approve": "manager"}]
    assert spec["notify"] == [
        {"on": "order.approved", "to": ["owner", "contact"], "template": "order_confirmed"}
    ]


def test_an_invalid_draft_is_repaired_once_with_the_reasons(sarvam: FakeSarvam, say: Say) -> None:
    broken = draft(opening="Visit http://example.test now")
    reply = say("Take orders", choice("draft_playbook"), broken, draft())
    assert [card["type"] for card in reply["cards"]] == ["playbook_draft"]
    repair = asked(sarvam)[2]
    assert repair["your_last_answer_was_rejected_because"] == [
        "opening: must not contain a web address",
        "put a space after a full stop",
    ]


def test_a_second_invalid_draft_is_reported_and_not_shown(sarvam: FakeSarvam, say: Say) -> None:
    reply = say("Take orders", choice("draft_playbook"), draft(questions=[]))
    assert reply["cards"] == []
    assert reply["text"].startswith("I could not make a complete draft.")
    assert "fields" in reply["text"]
    assert len(asked(sarvam)) == 3


@pytest.mark.parametrize("then", ["send_money", "log_feedback"])
def test_an_action_must_exist_and_fit_its_question(say: Say, then: str) -> None:
    question = draft()["questions"][0] | {"then": then}
    reply = say("Take orders", choice("draft_playbook"), draft(questions=[question]))
    assert reply["cards"] == []


@pytest.mark.parametrize("then", ["create_order", "", " "])
def test_a_spare_or_blank_action_costs_no_second_attempt(
    sarvam: FakeSarvam, say: Say, then: str
) -> None:
    items = draft()["questions"][0]
    address = SCORE | {"key": "deliver_to", "ask": "Where to?", "type": "address", "then": then}
    reply = say("Take orders", choice("draft_playbook"), draft(questions=[items, address]))
    spec = reply["cards"][0]["spec"]
    assert spec["actions"] == [{"use": "create_order", "from": "items", "approve": "manager"}]
    assert len(asked(sarvam)) == 2


def test_a_blank_action_without_any_other_is_asked_about(sarvam: FakeSarvam, say: Say) -> None:
    items = draft()["questions"][0] | {"then": ""}
    say("Take orders", choice("draft_playbook"), draft(questions=[items]), draft())
    assert len(asked(sarvam)) == 3


def test_a_question_that_does_not_fit_is_named_as_the_model_knows_it(
    sarvam: FakeSarvam, say: Say
) -> None:
    rating = SCORE | {"key": "rating", "then": "log_feedback"}
    say("Ask for a rating", choice("draft_playbook"), draft(questions=[rating]), draft())
    assert asked(sarvam)[2]["your_last_answer_was_rejected_because"] == [
        "question rating: its type is number, but log_feedback takes its value from a question of"
        " type text. Ask such a question for it, or use nothing."
    ]


def test_a_day_that_an_order_and_a_callback_could_both_mean_is_asked_about_once(
    sarvam: FakeSarvam, say: Say
) -> None:
    items = draft()["questions"][0]
    needed_by = SCORE | {"key": "needed_by", "ask": "By which day?", "type": "date"}
    callback = needed_by | {"then": "request_callback"}
    confused = draft(questions=[items, callback])
    reply = say("Orders", choice("draft_playbook"), confused, draft(questions=[items, needed_by]))
    [doubt] = asked(sarvam)[2]["your_last_answer_was_rejected_because"]
    assert doubt.startswith("question needed_by: request_callback means: ")
    assert [rule["use"] for rule in reply["cards"][0]["spec"]["actions"]] == ["create_order"]
    # A callback that was meant is kept: the same answer counts the second time.
    reply = say("Orders and callbacks", choice("draft_playbook"), confused)
    assert [rule["use"] for rule in reply["cards"][0]["spec"]["actions"]] == [
        "create_order",
        "request_callback",
    ]
    assert len(asked(sarvam)) == 3


def test_what_no_action_can_do_is_said_plainly(say: Say) -> None:
    reply = say(
        "Orders, and book a courier", choice("draft_playbook"), draft(not_possible=["Courier"])
    )
    assert reply["cards"][0]["problems"] == [
        "This needs an action that does not exist yet: Courier"
    ]


def test_a_change_keeps_the_key_the_limits_and_the_owners_approval(
    api: TestClient, owner: Headers, sarvam: FakeSarvam, say: Say, spec: Json
) -> None:
    playbook = api.post("/api/v1/playbooks", json=spec, headers=owner).json()
    visit = {
        "key": "visit_on",
        "ask": "On which day may we come?",
        "type": "date",
        "required": True,
        "options": [],
        "lowest": 0,
        "highest": 0,
        "then": "request_callback",
    }
    reply = say(
        "Also ask how clean it was",
        choice("change_playbook", playbook="b1"),
        draft(key="other", questions=[visit, SCORE], owner_must_approve=False),
    )
    assert asked(sarvam)[1]["current_playbook"]["goal"] == spec["goal"]
    [card] = reply["cards"]
    assert card["playbook_id"] == playbook["id"]
    assert card["based_on"] == {"version": 1, "revision": 1}
    changed = card["spec"]
    assert (changed["key"], changed["business_name"]) == ("visit-booking", "Example Clinic")
    assert changed["fields"][0]["within_days"] == 90
    assert changed["fields"][1]["key"] == "cleaning_score"
    assert changed["actions"][0]["approve"] == "owner"
    assert changed["notify"][0]["template"] == "visit_booked"
    saved = api.put(
        f"/api/v1/playbooks/{playbook['id']}/draft",
        json={**card["based_on"], "spec": changed},
        headers=owner,
    )
    assert saved.status_code == 200, saved.text


def test_a_new_key_never_repeats_a_saved_one(shop: Shop, say: Say) -> None:
    reply = say("Another", choice("draft_playbook"), draft(key="order-desk"))
    assert reply["cards"][0]["spec"]["key"] == "order-desk-2"
    # A name in Hindi leaves nothing for a key.
    reply = say("Another", choice("draft_playbook"), draft(key="दुकान"))
    assert reply["cards"][0]["spec"]["key"] == "playbook"


def test_a_registered_name_becomes_one_that_can_be_spoken() -> None:
    assert spoken("Sharma & Sons Pvt. Ltd.") == "Sharma & Sons Pvt Ltd"

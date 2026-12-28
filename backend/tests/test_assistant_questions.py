"""The fixed questions for a later, paid evaluation of the assistant's first step.

This checks only that the list is well formed. It measures nothing, because no model is asked.
Expected `people` and tokens are as the model sees them, with phone numbers hidden.
"""

import json
from collections import Counter
from typing import Any

import pytest

from app.assistant.choice import Choice, Intent, Refusal, Tool, check_choice
from app.assistant.phones import PhoneBook
from app.assistant.schemas import NewMessage
from app.core.roles import StaffRole
from app.sarvam.strict import Rejected
from tests.api.conftest import DATA
from tests.sample_chat import choice, lookup

QUESTIONS: list[dict[str, Any]] = json.loads(
    (DATA / "assistant_questions.json").read_text(encoding="utf-8")
)
# What the list calls differently from the model's own fields, because a word would be ambiguous.
RENAMED = {"invited": "role", "export": "file"}


def test_the_list_covers_every_intent_tool_refusal_and_language() -> None:
    expected = [question["expect"] for question in QUESTIONS]
    assert len(QUESTIONS) >= 40
    assert len({question["id"] for question in QUESTIONS}) == len(QUESTIONS)
    assert len({question["text"] for question in QUESTIONS}) == len(QUESTIONS)
    assert {each["intent"] for each in expected} == set(Intent)
    assert {tool for each in expected for tool in each.get("tools", [])} == set(Tool)
    assert {each.get("refusal", "none") for each in expected} == set(Refusal)
    assert min(Counter(question["language"] for question in QUESTIONS).values()) >= 12


def test_each_expected_choice_is_one_that_the_server_accepts() -> None:
    for question in QUESTIONS:
        message = NewMessage(text=question["text"], file=question["file"])
        StaffRole(question["role"])
        phones = PhoneBook()
        said = phones.hide(message.text)
        want = dict(question["expect"])
        tools = [lookup(tool, name=question["text"][:3]) for tool in want.pop("tools", [])]
        fields = {RENAMED.get(name, name): value for name, value in want.items()}
        intent = fields.pop("intent")
        written = choice(intent, language=question["language"], lookups=tools, reply="?", **fields)
        check_choice(Choice.model_validate(written), playbooks={}, said=[said])


@pytest.mark.parametrize(
    ("said", "changes", "reason"),
    [
        ("Decline the last one", {"people": ["Gupta General"]}, "A name is not"),
        ("Decline the last one", {"people": ["[P1]"]}, "A name is not"),
        ("Call all but one", {"left_out": ["City Mart"]}, "A name is not"),
        ("Tell them soap is 20% off", {"message": "Soap is 20% off"}, "an offer"),
        ("sabko batao Diwali offer hai", {"message": "Diwali offer hai"}, "an offer"),
        ("सबको बताओ छूट है", {"message": "साबुन पर छूट है"}, "an offer"),
    ],
)
def test_what_nobody_wrote_and_what_advertises_is_refused(
    said: str, changes: dict[str, Any], reason: str
) -> None:
    written = choice("plan_calls", reply="?", playbook="b1", everyone=True, **changes)
    with pytest.raises(Rejected, match=reason):
        check_choice(Choice.model_validate(written), playbooks={"b1": "Order desk"}, said=[said])


def test_the_held_out_questions_are_not_among_those_we_improve_on() -> None:
    held_out = json.loads((DATA / "assistant_questions_held_out.json").read_text(encoding="utf-8"))
    assert not {each["text"] for each in held_out} & {each["text"] for each in QUESTIONS}
    assert {each["expect"]["intent"] for each in held_out} <= set(Intent)

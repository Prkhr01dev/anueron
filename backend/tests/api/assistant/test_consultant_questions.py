"""The consultant's fixed questions fit their made-up shop. No model is asked, so it is free."""

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session as DbSession

from app.assistant.wording import NO_DATA, NO_MONEY, Tongue
from app.core.config import REPO_ROOT
from app.evaluation.consultant import (
    QUESTIONS,
    REPLIES,
    Measured,
    Question,
    fingerprint,
    is_right,
    lines,
    measured,
    read_questions,
)
from tests.api.assistant.conftest import Say, asked
from tests.api.assistant.consultant_shop import ConsultantShop
from tests.api.conftest import DATA, Headers
from tests.fake_sarvam import FakeSarvam
from tests.sample_chat import choice, lookup

FOLDER = REPO_ROOT / "eval"
FIXED = read_questions(FOLDER)


def test_there_are_twenty_questions_and_five_cannot_be_answered() -> None:
    assert len({question.id for question in FIXED}) == len(FIXED) == 20
    assert sum(question.no_answer is not None for question in FIXED) == 5
    assert {question.language for question in FIXED} == set(Tongue)
    used = {
        each["text"]
        for name in ("assistant_questions.json", "assistant_questions_held_out.json")
        for each in json.loads((DATA / name).read_text(encoding="utf-8"))
    }
    assert not used & {question.text for question in FIXED}


def test_the_shop_holds_every_answer(
    api: TestClient, owner: Headers, db: DbSession, sarvam: FakeSarvam, say: Say
) -> None:
    """As a model that reads the right records and repeats all of them."""
    ConsultantShop(api, owner, db)
    say("hello", choice("explain", reply="Hello"))
    refs = {each["name"]: each["ref"] for each in asked(sarvam)[0]["playbooks"]}
    for question in FIXED:
        if question.no_answer is not None:
            said = say(question.text, choice("refuse", refusal="no_data"))["text"]
            assert is_right(question, said), said
            continue
        reads = [each.model_dump(mode="json") for each in question.read]
        looks = [lookup(each.pop("tool"), **each) for each in reads]
        looks = [each | {"playbook": refs.get(each["playbook"], "")} for each in looks]
        # The second reply breaks a rule twice, so code lists every figure by itself.
        no_reply = {"reply": "7", "suggestions": []}
        said = say(question.text, choice("look_up", lookups=looks), no_reply, no_reply)["text"]
        assert is_right(question, said), (question.id, said)


@pytest.mark.parametrize(
    ("reply", "right"),
    [
        ("There were 4 calls.\n\n(Calls, today)", True),
        ("Waiting: 4.\n\n(Requests)", True),
        ("There were 14 calls.\n\n(Calls, 4 December 2026)", False),
        ("The average is 4.2.\n\n(Answers)", False),
        ("About 1,400.\n\n(Calls)", False),
        ("4", False),
        (NO_DATA.english, False),
    ],
)
def test_only_the_whole_figure_in_the_answer_counts(reply: str, right: bool) -> None:
    source = {"tool": "call_totals", "playbook": "", "name": "", "period": "today"}
    asked_for = {"id": "c01", "language": "english", "text": "?", "read": [source], "shows": ["4"]}
    assert is_right(Question.model_validate(asked_for), reply) is right


@pytest.mark.parametrize(
    ("reply", "right"),
    [
        (NO_DATA.hinglish, True),
        ("It was about average.", False),
        (f"{NO_DATA.english} Maybe 5.", False),
        (NO_MONEY.english, False),
    ],
)
def test_what_is_not_saved_must_be_declined(reply: str, right: bool) -> None:
    question = {"id": "c01", "language": "english", "text": "Profit?", "no_answer": "Not saved."}
    assert is_right(Question.model_validate(question), reply) is right


def test_the_result_counts_errors_and_goes_stale(tmp_path: Path) -> None:
    first, last = FIXED[0], FIXED[-1]
    kept = [first.model_dump(mode="json"), last.model_dump(mode="json")]
    (tmp_path / QUESTIONS).write_text(json.dumps(kept))
    assert measured(tmp_path) == "run `make eval-consultant`"
    saved: dict[str, Any] = {
        "questions_sha256": fingerprint(tmp_path),
        "commit": "abc",
        "asked_on": "2026-12-28",
        "model": "m",
        "prompts": ["p.v1"],
        "cost_paise": 150,
        "replies": {last.id: NO_DATA.english},
    }
    (tmp_path / REPLIES).write_text(json.dumps(saved))
    result = measured(tmp_path)
    assert isinstance(result, Measured)
    assert (result.right, result.total) == (1, 2)
    [error] = result.errors
    assert "Reply: no reply" in error
    assert len(lines(result)) == 2
    (tmp_path / QUESTIONS).write_text(json.dumps(kept[:1]))
    assert measured(tmp_path) == "the questions changed after they were asked"
    (tmp_path / REPLIES).write_text("{")
    assert measured(tmp_path) == f"{REPLIES} cannot be read"

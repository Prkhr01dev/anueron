"""What code settles by itself, whatever the model wrote (AGENTS rule 5)."""

import pytest

from app.assistant.choice import Choice, Intent, Refusal, Tool, check_choice
from app.assistant.figures import Fact, list_problems
from app.core.prompts import read_prompt
from app.sarvam.strict import Rejected
from tests.sample_chat import choice

PLAYBOOKS = {"b1": "Order desk"}


def _lookup(tool: str, **changes: str) -> dict[str, str]:
    return {"tool": tool, "playbook": "", "name": "", "period": "all_time", "day": ""} | changes


def _checked(text: str, lookup: dict[str, str], language: str = "english") -> Choice:
    written = choice("look_up", lookups=[lookup], language=language)
    return check_choice(Choice.model_validate(written), playbooks=PLAYBOOKS, said=[text])


@pytest.mark.parametrize(
    ("text", "chosen", "period"),
    [
        ("How many calls today?", "all_time", "today"),
        ("आज कितनी कॉल हुईं?", "all_time", "today"),
        ("kal kitni call hui?", "one_day", "yesterday"),
        ("कल कितनी कॉल हुईं?", "today", "yesterday"),
        # These say more than one day, so the model's choice stands.
        ("aaj tak kitni call hui?", "all_time", "all_time"),
        ("How many calls since yesterday?", "last_7_days", "last_7_days"),
        ("calls today and yesterday?", "last_7_days", "last_7_days"),
        ("आजकल कितनी कॉल होती हैं?", "all_time", "all_time"),
        ("How many calls?", "all_time", "all_time"),
    ],
)
def test_the_day_they_said_is_the_day_that_is_counted(text: str, chosen: str, period: str) -> None:
    day = "2025-12-27" if chosen == "one_day" else ""
    assert (
        _checked(text, _lookup("call_totals", period=chosen, day=day)).lookups[0].period == period
    )


@pytest.mark.parametrize(
    ("text", "written", "language"),
    [
        ("How many calls?", "hindi", "english"),
        ("kitni call hui?", "hindi", "hinglish"),
        ("कितनी call हुई?", "hinglish", "hindi"),
        ("kitni call hui?", "hinglish", "hinglish"),
    ],
)
def test_the_answer_comes_in_their_letters(text: str, written: str, language: str) -> None:
    assert _checked(text, _lookup("call_totals"), written).language == language


@pytest.mark.parametrize(
    ("text", "tool"),
    [
        ("What did Asha order?", "recent_orders"),
        ("Asha ne kya mangwaya?", "recent_orders"),
        ("May we call Asha about the order?", "find_contact"),
        ("Is Asha saved?", "find_contact"),
    ],
)
def test_what_someone_ordered_is_looked_up_in_the_orders(text: str, tool: str) -> None:
    assert _checked(text, _lookup("find_contact", name="Asha")).lookups[0].tool == tool


@pytest.mark.parametrize("chosen", ["", "b1"])
@pytest.mark.parametrize(
    ("text", "playbook"),
    [("How many calls today?", ""), ("How many calls did the order desk get?", "b1")],
)
def test_one_playbook_is_counted_only_when_they_name_it(
    text: str, playbook: str, chosen: str
) -> None:
    assert _checked(text, _lookup("call_totals", playbook=chosen)).lookups[0].playbook == playbook


@pytest.mark.parametrize(
    ("reply", "is_fine"),
    [
        ("{{shop}} shops are saved:{{list}}", True),
        ("Shops: {{shop}}.\n{{list}}", False),
        ("{{shop}} shops are saved: {{total}}. They are:{{list}}", False),
        ("{{list}} are saved.", True),
        ("They are {{list}} here.", False),
        ("{{shop}} shops are saved.", False),
    ],
)
def test_a_count_or_a_list_never_stands_in_a_misleading_place(reply: str, is_fine: bool) -> None:
    facts = {
        "shop": Fact("Shops", "2", 2),
        "total": Fact("Contacts", "4", 4),
        "list": Fact("Contacts", "\n- Asha", {"lines": 1}),
    }
    assert (list_problems(reply, facts, {"list"}) == []) is is_fine


def test_the_model_is_told_about_every_choice_it_has() -> None:
    told = read_prompt("assistant_choose.v4").text
    choices = [*Intent, *Tool, *(each for each in Refusal if each != "none")]
    assert [each.value for each in choices if f"- `{each.value}`" not in told] == []


def test_only_a_products_name_may_be_written_in_other_letters() -> None:
    soap = _lookup("product_stock", name="soap")
    assert _checked("साबुन कितना बचा है?", soap, "hindi").lookups[0].name == "soap"
    for text, lookup in (
        ("How much is left?", soap),
        ("आशा को कॉल कर सकते हैं?", _lookup("find_contact", name="Asha")),
    ):
        with pytest.raises(Rejected):
            _checked(text, lookup)

"""Whole calls, from the first word to the approval (FR-1, FR-4, FR-7).

With every playbook in `playbooks/`, so a new file there is tested too, and with the fourth one.
"""

import ast
from datetime import date, datetime

import pytest

from app.calls.models import Call
from app.contacts.models import Contact
from app.core.config import REPO_ROOT
from app.core.language import Language
from app.core.prompts import read_prompt
from app.core.roles import Role
from app.core.schemas import IST
from app.playbooks.files import read_playbooks
from app.playbooks.spec import Direction, PlaybookSpec
from tests.api.conftest import DATA, Headers, SignIn
from tests.api.test_incoming_calls import AGENT
from tests.api.test_lookup import LOOKUP
from tests.api.whole_calls.shop import LINE_MS, ORDERED, STOCK, Json, Shop, Way, Work, reply_to

PLAYBOOKS = read_playbooks(REPO_ROOT / "playbooks") | read_playbooks(DATA)
NOTICE = {
    Language.HINDI: ("AI असिस्टेंट बोल रहा हूँ", "यह कॉल रिकॉर्ड की जा रही है"),
    Language.ENGLISH: ("I'm the AI assistant for", "This call is being recorded"),
}
# People can ring only a playbook for incoming calls. Any playbook can be tried in the browser.
WAYS = [(Way.BROWSER, name) for name in PLAYBOOKS] + [
    (Way.PHONE, name)
    for name, spec in PLAYBOOKS.items()
    if spec.direction is not Direction.OUTBOUND
]
every_way = pytest.mark.parametrize(("way", "name"), WAYS)


def as_body(spec: PlaybookSpec) -> Json:
    return spec.model_dump(mode="json", by_alias=True)


@every_way
def test_a_playbook_runs_from_the_first_word_to_the_approval(
    shop: Shop, work: Work, sign_in: SignIn, way: Way, name: str
) -> None:
    spec = PLAYBOOKS[name]
    script, before = shop.records(spec), shop.business()
    talk = shop.call(way, as_body(spec))

    # The agent got this playbook, although another version was published during the call.
    told = talk.told
    beginning = told["opening"] + told["goal"].partition(spec.goal)[0]
    assert all(words in beginning for words in (*NOTICE[spec.languages[0]], spec.opening))
    assert spec.goal in told["goal"]
    assert all(asked.ask in told["questions"] for asked in spec.fields)
    assert told["languages"] == ", ".join(each.spoken_name for each in spec.languages)
    saved = shop.db.get_one(Call, talk.call_id)
    assert saved.playbook_spec == as_body(spec)
    if way is Way.PHONE:
        caller = shop.db.get_one(Contact, saved.contact_id)
        assert (caller.kind, caller.name) == ("new", None)

    work()
    call = shop.get(f"calls/{talk.call_id}")
    assert (call["source"], call["state"], call["playbook_version"]) == (way, "completed", 1)
    assert call["recording_ms"] == len(script) * LINE_MS
    assert [line["text"] for line in call["transcript"]] == script
    called_on = datetime.fromisoformat(call["started_at"]).astimezone(IST).date()
    said = {
        asked["key"]: reply_to(asked, called_on) for asked in spec.model_dump(mode="json")["fields"]
    }
    assert {value["field_key"]: found_in(value) for value in call["values"]} == said
    assert {value["status"] for value in call["values"]} == {"verified"}

    # Every action of the playbook is asked for, and none has happened.
    asked_for = {each["action"]: each for each in call["proposals"]}
    assert asked_for.keys() == {rule.use for rule in spec.actions}
    assert shop.business() == before
    for rule in spec.actions:
        path = f"proposals/{asked_for[rule.use]['id']}"
        request = shop.get(path)
        assert (request["status"], request["warnings"]) == ("ready", [])
        assert request["approver"] == rule.approve
        assert request["payload"] == wanted(shop, rule.use, said[rule.source][1], spec)
        approve_as(shop, sign_in, path, Role(rule.approve))

    orders = shop.get("orders")["items"]
    if "create_order" not in asked_for:
        assert (orders, shop.business()) == ([], before | {"approvals": len(spec.actions)})
        return
    [order] = orders
    assert [(line["product_name"], line["quantity"]) for line in order["lines"]] == [
        ("Washing powder 1 kg", ORDERED)
    ]
    assert shop.business()["Washing powder 1 kg"] == STOCK - ORDERED


def found_in(value: Json) -> tuple[str, object]:
    """The words behind a value, and the value itself. Of goods, how many."""
    [quote] = value["quotes"]
    found = value["value"]
    return quote["text"], found["quantity"] if isinstance(found, dict) else found


def wanted(shop: Shop, action: str, value: object, spec: PlaybookSpec) -> Json:
    match action:
        case "create_order":
            order: Json = {"items": [{"product_id": str(shop.powder), "quantity": value}]}
            if any(asked.type == "address" for asked in spec.fields):
                order["address"] = reply_to({"type": "address"}, date.min)[1]
            return order
        case "log_feedback":
            return {"comment": value}
        case "request_callback":
            return {"callback_on": value}
    raise AssertionError(f"Say here what {action} should ask for.")


def approve_as(shop: Shop, sign_in: SignIn, path: str, approver: Role) -> None:
    """Everyone below the approver is refused first, and changes nothing."""

    def approve(headers: Headers) -> int:
        url, seen = f"/api/v1/{path}/approve", {"version": 1}
        return int(shop.api.post(url, json=seen, headers=headers).status_code)

    before = shop.business()
    assert approve(AGENT) == 401
    assert approve(sign_in(Role.DEMO)) == 403
    if approver is Role.OWNER:
        assert approve(sign_in(Role.MANAGER)) == 403
    assert shop.business() == before
    assert approve(sign_in(approver)) == 200
    assert shop.get(path)["status"] == "approved"


@pytest.mark.parametrize("way", Way)
def test_the_agent_learns_during_an_order_what_is_there_and_changes_nothing(
    shop: Shop, work: Work, way: Way
) -> None:
    spec = PLAYBOOKS["order-desk.yaml"]
    shop.records(spec)

    def look_up(told: Json) -> None:
        before = shop.business()
        # As Sarvam's tool sends it, with the variable that we gave this very call.
        names = ["वॉशिंग पाउडर", "wool shawl", "soap", "lamp"]
        body = {"names": names, "business": told["business"]}
        answer = shop.api.post(LOOKUP, headers=AGENT, json=body).json()
        assert [
            {match["name"]: match["in_stock"] for match in each["matches"]} for each in answer
        ] == [
            {"Washing powder 1 kg": True},
            {"Wool shawl": False},
            {"Soap red": False, "Soap blue": False},
            {},
        ]
        # What to do with each of these answers.
        assert "In stock now: Washing powder 1 kg" in told["goal"]
        assert "Not in stock now: " in told["goal"]
        assert "If several fit, name two or three and ask which one" in told["goal"]
        assert "still unclear after asking once" in told["hand_over_when"]
        assert shop.business() == before

    talk = shop.call(way, as_body(spec), look_up)
    work()
    [request] = shop.get(f"calls/{talk.call_id}")["proposals"]
    assert (request["action"], request["status"]) == ("create_order", "ready")


@pytest.mark.parametrize(
    ("languages", "opening"),
    [
        (["hi-IN", "en-IN"], "ऑर्डर लिखवा दीजिए।"),
        (["en-IN", "hi-IN"], "You can order on this call."),
    ],
    ids=["hindi", "english"],
)
@every_way
def test_the_agent_is_told_to_read_back_and_that_a_manager_confirms(
    shop: Shop, way: Way, name: str, languages: list[str], opening: str
) -> None:
    """In the instructions as Sarvam fills them. Whether the agent obeys, only a real call shows."""
    body: Json = as_body(PLAYBOOKS[name]) | {"languages": languages, "opening": opening}
    told = shop.call(way, body).told
    beginning = told["opening"] + told["goal"].partition(body["goal"])[0]
    assert opening in beginning
    assert all(words in beginning for words in NOTICE[Language(languages[0])])
    instructions = read_prompt("voice_agent.v5").text
    for variable, text in told.items():
        instructions = instructions.replace(f"{{{{{variable}}}}}", text)
    assert "{{" not in instructions
    assert "Say everything back once" in told["questions"]
    ending = instructions.partition("Before you end:")[2]
    assert "every product noted since the start of the call with its quantity" in ending
    assert "Ask whether it is right" in ending
    assert "Say that a manager will look at it and confirm it." in ending
    if any(rule["use"] == "create_order" for rule in body["actions"]):
        assert "read the order back" in told["goal"].lower()
        assert "a manager will confirm it" in told["goal"]


def test_the_application_names_no_playbook() -> None:
    """A job that needs its own code is no playbook (FR-1)."""
    names = {name for file, spec in PLAYBOOKS.items() for name in (file, spec.key, spec.name)}
    found = [
        f"{path.name}:{node.lineno}"
        for path in (REPO_ROOT / "backend" / "app").rglob("*.py")
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Constant) and node.value in names
    ]
    assert found == []

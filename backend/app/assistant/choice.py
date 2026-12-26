"""What the model may choose, and the checks a choice must pass before code acts on it.

Nothing here is an ID, a query or a figure: only words from fixed lists, short references that
code gave out, and names and messages in the person's own words.
"""

import re
from collections.abc import Collection, Sequence
from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import TypeAdapter, ValidationError

from app.assistant.figures import problems_in
from app.assistant.phones import TOKEN
from app.assistant.wording import Tongue
from app.calls.selection import CallDay
from app.contacts.models import ContactKind
from app.core.errors import describe_validation
from app.core.text import comparable
from app.evidence.numbers import numbers_in
from app.runs.schemas import RunMessage
from app.sarvam.strict import Rejected, StrictShape

# What is said to people must not advertise. The owner confirms that too, before a run starts.
_OFFER = re.compile(
    r"\b(offer|discount|sale|chh?oo?t|promo\w*|scheme|cashback)\b|\d\s*%|percent off"
    r"|ऑफ़?र|छूट|डिस्काउंट|सेल\b|कैशबैक",
    re.IGNORECASE,
)
MAX_LOOKUPS = 6
MAX_PEOPLE = 20


class Intent(StrEnum):
    DRAFT_PLAYBOOK = "draft_playbook"
    CHANGE_PLAYBOOK = "change_playbook"
    PUBLISH_PLAYBOOK = "publish_playbook"
    TEST_CALL = "test_call"
    PLAN_CALLS = "plan_calls"
    STOP_RUN = "stop_run"
    UPLOAD = "upload"
    REVIEW_REQUESTS = "review_requests"
    STOP_CONTACTING = "stop_contacting"
    INVITE = "invite"
    OPEN_SCREEN = "open_screen"
    EXPORT = "export"
    LOOK_UP = "look_up"
    EXPLAIN = "explain"
    ASK = "ask"
    REFUSE = "refuse"


OWNER_INTENTS = frozenset(
    {
        Intent.DRAFT_PLAYBOOK,
        Intent.CHANGE_PLAYBOOK,
        Intent.PUBLISH_PLAYBOOK,
        Intent.PLAN_CALLS,
        Intent.STOP_RUN,
        Intent.UPLOAD,
        Intent.INVITE,
    }
)


class Refusal(StrEnum):
    NONE = "none"
    ADVERTISING = "advertising"
    BUYING_NUMBERS = "buying_numbers"
    MONEY = "money"
    HEALTH = "health"
    WITHOUT_A_PERSON = "without_a_person"
    NO_DATA = "no_data"
    NOT_POSSIBLE = "not_possible"


class Tool(StrEnum):
    """Everything the assistant can read. Each one only reads."""

    CALL_TOTALS = "call_totals"
    RECENT_CALLS = "recent_calls"
    OPEN_APPROVALS = "open_approvals"
    RECENT_ORDERS = "recent_orders"
    PRODUCT_STOCK = "product_stock"
    CONTACT_TOTALS = "contact_totals"
    FIND_CONTACT = "find_contact"
    PLAYBOOKS = "playbooks"
    FINDINGS = "findings"


class Period(StrEnum):
    TODAY = "today"
    YESTERDAY = "yesterday"
    LAST_7_DAYS = "last_7_days"
    ONE_DAY = "one_day"
    ALL_TIME = "all_time"


class KindChoice(StrEnum):
    ANY = "any"
    NEW = ContactKind.NEW
    SHOP = ContactKind.SHOP
    DEALER = ContactKind.DEALER
    CUSTOMER = ContactKind.CUSTOMER

    @property
    def kind(self) -> ContactKind | None:
        return None if self is KindChoice.ANY else ContactKind(self)


class Lookup(StrictShape):
    tool: Tool
    playbook: str
    name: str
    period: Period
    day: str


class Choice(StrictShape):
    language: Tongue
    intent: Intent
    refusal: Refusal
    reply: str
    suggestions: list[str]
    lookups: list[Lookup]
    playbook: str
    run: str
    everyone: bool
    kind: KindChoice
    people: list[str]
    left_out: list[str]
    message: str
    decision: Literal["none", "approve", "decline"]
    screen: Literal["none", "today", "approvals", "calls", "orders", "contacts", "products"]
    file: Literal["none", "contacts", "products", "calls", "results"]
    period: Period
    day: str
    search: str
    role: Literal["none", "owner", "manager"]


class Answer(StrictShape):
    reply: str
    suggestions: list[str]


def check_choice(choice: Choice, *, playbooks: Collection[str], said: Sequence[str]) -> Choice:
    """`said` is what the person wrote lately, with phone numbers still hidden."""
    problems: list[str] = []
    match choice.intent:
        case Intent.ASK | Intent.EXPLAIN:
            problems += problems_in(choice.reply)
        case Intent.LOOK_UP:
            if not 1 <= len(choice.lookups) <= MAX_LOOKUPS:
                problems.append(f"lookups must hold 1 to {MAX_LOOKUPS} entries.")
            for lookup in choice.lookups[:MAX_LOOKUPS]:
                problems += _lookup_problems(lookup, playbooks)
        case Intent.PLAN_CALLS if choice.message:
            problems += _message_problems(choice.message, said)
        case Intent.REFUSE if choice.refusal is Refusal.NONE:
            problems.append("refusal must name the reason.")
        case Intent.OPEN_SCREEN | Intent.EXPORT:
            problems += _day_problems(choice.period, choice.day)
    problems += _name_problems(choice, said)
    if len(choice.people) > MAX_PEOPLE:
        problems.append(f"people must hold at most {MAX_PEOPLE} names.")
    if problems:
        raise Rejected(problems)
    return choice


def _name_problems(choice: Choice, said: Sequence[str]) -> list[str]:
    """A person or product that nobody wrote was made up, and could reach the wrong one."""
    words = comparable(" ".join(said))
    named = [*choice.people, *choice.left_out, *(each.name for each in choice.lookups)]
    if all(comparable(name) in words for name in named):
        return []
    return ["A name is not in what they wrote. Copy names and tokens exactly, or leave them out."]


def _lookup_problems(lookup: Lookup, playbooks: Collection[str]) -> list[str]:
    problems = _day_problems(lookup.period, lookup.day)
    if lookup.playbook and lookup.playbook not in playbooks:
        problems.append("A lookup names a playbook that does not exist. Use a ref from the list.")
    if lookup.tool is Tool.FINDINGS and lookup.period is Period.LAST_7_DAYS:
        problems.append("findings cover one day or all_time, not last_7_days.")
    if lookup.tool is Tool.FIND_CONTACT and not lookup.name.strip():
        problems.append("find_contact needs a name.")
    return problems


def _day_problems(period: Period, day: str) -> list[str]:
    if period is not Period.ONE_DAY:
        return []
    try:
        read_day(day)
    except ValidationError:
        return ["day must be a date such as 2026-12-25."]
    return []


def _message_problems(message: str, said: Sequence[str]) -> list[str]:
    """The message is spoken to real people, so each number in it must be the person's own."""
    words = " \n ".join(said)
    problems = []
    if numbers_in(TOKEN.sub(" ", message)) - numbers_in(TOKEN.sub(" ", words)):
        problems.append("message holds a number that the person did not write.")
    if _OFFER.search(message):
        problems.append("message announces an offer. Use refuse with advertising.")
    if TOKEN.search(message):
        problems.append("message cannot hold a phone number. Use ask and say so.")
    try:
        TypeAdapter(RunMessage).validate_python(message)
    except ValidationError as error:
        problems += [f"message {each}" for each in describe_validation(error.errors()).split("; ")]
    return problems


def read_day(text: str) -> date:
    day: date = TypeAdapter(CallDay).validate_python(text)
    return day

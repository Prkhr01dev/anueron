"""The assistant's read-only tools. Each reuses a service that a screen already uses.

The session is read-only in PostgreSQL itself, so not even a mistake here could change a record.
"""

from collections import Counter
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.registry import ActionRegistry
from app.actions.schemas import ProposalFilter, ProposalSummary
from app.actions.service import count_open, list_proposals
from app.assistant.choice import Lookup, Period, Tool, read_day
from app.assistant.context import Turn
from app.assistant.figures import Fact
from app.assistant.models import LONGEST_QUOTE
from app.assistant.phones import TOKEN, PhoneBook
from app.calls.repository import call as find_call
from app.calls.schemas import CallFilter, CallSummary
from app.calls.selection import CallSelection
from app.calls.service import list_calls
from app.commerce.catalogue import find_products, list_products
from app.commerce.orders import list_orders
from app.commerce.schemas import OrderDetail, OrderFilter, ProductFilter
from app.contacts.models import ConsentPurpose
from app.contacts.schemas import ContactFilter, ContactSummary
from app.contacts.service import find_by_phone, list_contacts
from app.core.config import Settings
from app.core.deps import SessionFactory
from app.core.fields import FieldType
from app.core.schemas import IST
from app.core.text import JOINERS
from app.evidence.models import ReviewReason, ValueStatus
from app.evidence.repository import captured_values
from app.evidence.schemas import CheckedValue, LineItem
from app.playbooks.spec import PlaybookField, PlaybookSpec
from app.results.metrics import load_catalogue
from app.results.repository import snapshot
from app.results.schemas import CallCounts, Finding, ResultFilter
from app.results.service import RESPONDENTS, call_counts, findings, list_results

_LINES = 5
_FINDINGS = 8


@dataclass(frozen=True)
class Result:
    """What one tool found. `facts` is empty when there is nothing to tell."""

    about: str
    """Which records it covers, for the person: the model could describe them wrongly."""
    facts: Mapping[str, Fact]


def read_only(sessions: SessionFactory) -> SessionFactory:
    """The same sessions on connections where PostgreSQL refuses every write."""
    options = {**sessions.kw}
    options["bind"] = options["bind"].execution_options(postgresql_readonly=True)
    return SessionFactory(class_=sessions.class_, **options)


@dataclass(frozen=True)
class Reader:
    sessions: SessionFactory
    """From `read_only`."""
    settings: Settings
    actions: ActionRegistry

    async def look_up(self, lookup: Lookup, turn: Turn) -> Result:
        tools: Mapping[Tool, Callable[[AsyncSession, Lookup, Turn], Awaitable[Result]]] = {
            Tool.CALL_TOTALS: _call_totals,
            Tool.RECENT_CALLS: _recent_calls,
            Tool.OPEN_APPROVALS: self._open_approvals,
            Tool.RECENT_ORDERS: _recent_orders,
            Tool.PRODUCT_STOCK: _product_stock,
            Tool.CONTACT_TOTALS: _contact_totals,
            Tool.FIND_CONTACT: self._find_contact,
            Tool.PLAYBOOKS: _playbooks,
            Tool.FINDINGS: _findings,
        }
        async with self.sessions() as session:
            return await tools[lookup.tool](session, lookup, turn)

    async def _open_approvals(self, session: AsyncSession, lookup: Lookup, _: Turn) -> Result:
        query = ProposalFilter(is_open=True, q=_search(lookup), limit=100)
        page = await list_proposals(session, self.actions, query)
        count = len(page.items) if query.q else (await count_open(session)).count
        shown = f"{count}{'+' if query.q and page.next_before else ''}"
        facts = {"waiting": Fact("Waiting for a decision", shown, shown)}
        if page.items:
            facts["list"] = _listed("Newest", [_request_line(each) for each in page.items])
        return Result("Requests waiting for a decision", facts)

    async def _find_contact(self, session: AsyncSession, lookup: Lookup, turn: Turn) -> Result:
        contacts = await matching_contacts(session, self.settings, turn.phones, lookup.name)
        lines = [_contact_line(contact) for contact in contacts]
        states = Counter(_may_be_called(contact) for contact in contacts)
        if not lines:
            return Result("Saved contacts", {})
        facts = {"list": _listed("Contacts", lines, seen={"may_be_called": states})}
        return Result("Saved contacts", facts)


async def matching_contacts(
    session: AsyncSession, settings: Settings, phones: PhoneBook, name: str
) -> list[ContactSummary]:
    """Everyone whose name holds the text, or the one person with that whole phone number."""
    only = None
    q = searchable(name)
    if TOKEN.search(q):
        only = await find_by_phone(session, settings, phones.restore(q))
        q = only.phone_last4 if only else ""
    if not q:
        return []
    page = await list_contacts(session, ContactFilter(q=q, limit=100))
    found = [ContactSummary.model_validate(row, from_attributes=True) for row in page.items]
    return [each for each in found if only is None or each.id == only.id]


async def _call_totals(session: AsyncSession, lookup: Lookup, turn: Turn) -> Result:
    playbook = _playbook_id(lookup, turn)
    async with snapshot(session):
        catalogue = await load_catalogue(session)
        counted = [
            await call_counts(
                session,
                catalogue,
                CallSelection(date=day, playbook=playbook),
                turn.user.role,
            )
            for day in _days(lookup, turn.today)
        ]
    labels = {
        "attempted": "Calls made",
        "connected": "Reached a person",
        "completed": "Completed",
        "ended_early": "Ended early",
        "not_reached": "Not reached",
        "processing": "Still processing",
    }
    totals = {
        name: sum(getattr(counts, name) for counts in counted) for name in CallCounts.model_fields
    }
    facts = {name: Fact(labels[name], str(total), total) for name, total in totals.items()}
    return Result(f"{RESPONDENTS}. Calls{_scope(lookup, turn)}", facts)


async def _recent_calls(session: AsyncSession, lookup: Lookup, turn: Turn) -> Result:
    """Who was on the phone, and what was noted from it."""
    calls: list[CallSummary] = []
    for day in _days(lookup, turn.today):
        query = CallFilter(
            date=day, playbook=_playbook_id(lookup, turn), q=_search(lookup), limit=_LINES + 1
        )
        page = await list_calls(session, query)
        calls += [CallSummary.model_validate(row, from_attributes=True) for row in page.items]
        if len(calls) > _LINES:
            break
    lines = [await _call_line(session, call) for call in calls[:_LINES]]
    lines += ["…"] * (len(calls) > _LINES)
    facts = {"list": _listed("Newest", lines, _LINES + 1)} if lines else {}
    return Result(f"{RESPONDENTS}. Calls{_scope(lookup, turn)}", facts)


async def _recent_orders(session: AsyncSession, lookup: Lookup, turn: Turn) -> Result:
    orders: list[OrderDetail] = []
    is_complete = True
    for day in _days(lookup, turn.today):
        page = await list_orders(session, OrderFilter(date=day, q=_search(lookup), limit=100))
        orders += page.items
        is_complete &= page.next_before is None
    facts = {"count": Fact("Orders", str(len(orders)), len(orders))} if is_complete else {}
    if orders:
        facts["list"] = _listed("Newest", [_order_line(order) for order in orders])
    return Result(f"Orders{_scope(lookup, turn)}", facts)


async def _product_stock(session: AsyncSession, lookup: Lookup, _: Turn) -> Result:
    about = "Stock now"
    if not lookup.name.strip():
        page = await list_products(session, ProductFilter(limit=2 * _LINES))
        lines = [f"{item.name}: {item.available} {item.unit}" for item in page.items]
        return Result(about, {"list": _listed("Products", lines, 2 * _LINES)} if lines else {})
    products = await find_products(session, lookup.name)
    if len(products) == 1:
        [product] = products
        stock = f"{product.available} {product.unit}"
        facts = {
            "name": Fact("Product", product.name, _HIDDEN),
            "available": Fact("In stock", stock, product.available),
        }
        return Result(about, facts)
    lines = [f"{item.name}: {item.available} {item.unit}" for item in products]
    return Result(about, {"list": _listed("Products that match", lines)} if lines else {})


async def _contact_totals(_: AsyncSession, __: Lookup, turn: Turn) -> Result:
    total = sum(turn.contacts.values())
    facts = {"total": Fact("Contacts", str(total), total)} | {
        kind.value: Fact(kind.capitalize(), str(count), count)
        for kind, count in turn.contacts.items()
    }
    return Result("Saved contacts", facts)


async def _playbooks(_: AsyncSession, __: Lookup, turn: Turn) -> Result:
    if not turn.playbooks:
        return Result("Playbooks", {})
    count = len(turn.playbooks)
    lines = [f"{each.name}: {each.state}" for each in turn.playbooks]
    facts = {
        "count": Fact("Playbooks", str(count), count),
        "list": _listed("Playbooks", lines, 2 * _LINES),
    }
    return Result("Playbooks", facts)


async def _findings(session: AsyncSession, lookup: Lookup, turn: Turn) -> Result:
    [day] = _days(lookup, turn.today)
    playbook = _playbook_id(lookup, turn)
    async with snapshot(session):
        catalogue = await load_catalogue(session)
        selection = CallSelection(date=day, playbook=playbook)
        found = await findings(session, catalogue, selection, turn.user.role)
    facts = {
        f"answer_{number}": _finding(finding) for number, finding in enumerate(found[:_FINDINGS], 1)
    }
    page = await list_results(
        session, ResultFilter(date=day, playbook=playbook, limit=100), turn.user.role
    )
    comments: dict[str, list[str]] = {}
    for call in page.items:
        for value in call.values:
            if value.type is FieldType.TEXT and value.status is ValueStatus.VERIFIED:
                comments.setdefault(value.question, []).append(f"“{value.value}”")
    for number, (question, words) in enumerate(comments.items(), 1):
        facts[f"comments_{number}"] = _listed(question, words, seen={"question": question})
    return Result(f"{RESPONDENTS}. Verified answers{_scope(lookup, turn)}", facts)


_HIDDEN = "text from a file, a contact or a call; code shows it to the person"


def _listed(
    label: str, lines: Sequence[str], most: int = _LINES, seen: Mapping[str, object] | None = None
) -> Fact:
    shown = [f"\n- {line[:LONGEST_QUOTE]}" for line in lines[:most]]
    if len(lines) > most:
        shown.append("\n- …")
    return Fact(label, "".join(shown), {**(seen or {}), "lines": len(shown), "content": _HIDDEN})


def _finding(finding: Finding) -> Fact:
    """Every figure carries its sample size. Below five answers there is no average (PRD 8)."""
    size = f"(n = {finding.sample_size})"
    seen: dict[str, object] = {"question": finding.question, "answers": finding.sample_size}
    if finding.average is not None:
        shown = f"{finding.average:g} {size}"
        seen["average"] = finding.average
    elif finding.choices is not None:
        shown = ", ".join(f"{each.option}: {each.count}" for each in finding.choices) + f" {size}"
        seen["choices"] = {each.option: each.count for each in finding.choices}
    elif finding.answers:
        shown = ", ".join(str(answer.value) for answer in finding.answers) + f" {size}"
        seen["note"] = "Too few answers for an average. They are listed one by one."
    else:
        shown = size
        seen["note"] = "Nobody gave a clear answer."
    return Fact(finding.question, shown, seen)


async def _call_line(session: AsyncSession, call: CallSummary) -> str:
    saved = await find_call(session, call.id)
    fields = PlaybookSpec.model_validate(saved.playbook_spec).fields if saved else []
    asked = {field.key: field for field in fields}
    noted = [
        _noted(asked[value.field_key], value)
        for value in await captured_values(session, call.id)
        if value.value is not None and value.field_key in asked
    ]
    said = "; ".join(noted) or f"{call.state.replace('_', ' ')}, nothing noted"
    at = (call.started_at or call.created_at).astimezone(IST)
    return f"{call.contact_name}, {at.day} {at:%b, %H:%M}: {said}"


def _noted(field: PlaybookField, value: CheckedValue) -> str:
    if field.type is FieldType.LINE_ITEMS:
        item = LineItem.model_validate(value.value)
        amount = "" if item.quantity is None else f" × {item.quantity:g} {item.unit or ''}".rstrip()
        text = f"{item.item or item.name or 'something unclear'}{amount}"
    elif field.type in (FieldType.TEXT, FieldType.ADDRESS):
        # Without the words: a line cuts them, and then the privacy deletion could not find them.
        text = f"{field.ask} (answered, hear it in the call)"
    else:
        text = f"{field.ask} {value.value}"
    if value.review_reason is ReviewReason.NO_MATCH:
        return f"{text} (not in the catalogue)"
    return text if value.status is ValueStatus.VERIFIED else f"{text} (to check)"


def _request_line(request: ProposalSummary) -> str:
    asked = request.summary or "some values are unclear"
    return f"{request.contact_name}: {asked} ({request.playbook})"


def _order_line(order: OrderDetail) -> str:
    items = ", ".join(f"{line.product_name} × {line.quantity} {line.unit}" for line in order.lines)
    return f"{order.contact_name}: {items}"


def _may_be_called(contact: ContactSummary) -> str:
    if contact.is_suppressed:
        return "do not contact"
    if ConsentPurpose.AI_CALL in contact.consents:
        return "agreed to calls"
    return "no consent for calls"


def _contact_line(contact: ContactSummary) -> str:
    return f"{contact.name} ({contact.kind}): {_may_be_called(contact)}"


def _search(lookup: Lookup) -> str | None:
    """None when no name was given, or when it cannot be the name of anything."""
    return searchable(lookup.name) or None


def searchable(name: str) -> str:
    """A model's text as a search term: one line, without hidden characters."""
    plain = (char for char in " ".join(name.split()) if char.isprintable() or char in JOINERS)
    return "".join(plain)[:100].strip()


def _playbook_id(lookup: Lookup, turn: Turn) -> UUID | None:
    return next((each.id for each in turn.playbooks if each.ref == lookup.playbook), None)


def _days(lookup: Lookup, today: date) -> list[date | None]:
    """Newest first. A single None means every day."""
    match lookup.period:
        case Period.TODAY:
            return [today]
        case Period.YESTERDAY:
            return [today - timedelta(days=1)]
        case Period.LAST_7_DAYS:
            return [today - timedelta(days=ago) for ago in range(7)]
        case Period.ONE_DAY:
            return [read_day(lookup.day)]
        case Period.ALL_TIME:
            return [None]


def _scope(lookup: Lookup, turn: Turn) -> str:
    days = _days(lookup, turn.today)
    newest, oldest = days[0], days[-1]
    if newest is None or oldest is None:
        when = ", all days"
    elif newest == oldest:
        when = f", {_written(newest)}"
    else:
        when = f", {_written(oldest)} to {_written(newest)}"
    name = next((each.name for each in turn.playbooks if each.ref == lookup.playbook), None)
    return f"{when}, {name}" if name else when


def _written(day: date) -> str:
    return f"{day.day} {day:%B %Y}"

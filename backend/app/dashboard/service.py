"""The sections of the dashboard. Each stands alone, so a slow one never holds up the others."""

from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from datetime import date as Day
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import CallState
from app.calls.repository import spent_paise
from app.calls.selection import EXCLUSIVE, CallOutcome, CallSelection
from app.commerce.order_repository import open_orders
from app.core.config import Settings
from app.core.errors import found
from app.core.paging import AnyRow
from app.core.roles import Role
from app.core.schemas import IST
from app.dashboard import call_counts, order_counts, trust_counts
from app.dashboard.schemas import (
    Attention,
    BestCustomer,
    CallFigures,
    CallPath,
    ChangedField,
    Costs,
    DashboardQuery,
    DayCalls,
    FindingFigures,
    HourCalls,
    IncomingCalls,
    OrderedProduct,
    PeopleFigures,
    Period,
    PreviousCalls,
    ProductFigures,
    QualityCounts,
    QualityFigures,
    QuietCustomer,
    QuietCustomers,
    RunningOut,
    Talk,
    ValueCount,
    WaitingRequests,
)
from app.evidence.models import ValueStatus
from app.identity.models import Plan
from app.identity.repository import business
from app.playbooks.repository import playbook as find_playbook
from app.results.metrics import MIN_FOR_AVERAGE, load_catalogue
from app.results.repository import snapshot
from app.results.service import RESPONDENTS, findings

_MIN_FOR_HOURS = 20
_MIN_ORDER_DAYS = 3
_SOON_DAYS = 7
# What runs out soon is about now, so it never depends on the days that are shown.
_PACE_DAYS = 7
_TOP_PRODUCTS = 8
_TOP_PEOPLE = 5
# As many as one call plan is likely to hold. The count says how many there are.
_QUIET_PEOPLE = 20
_TOP_FIELDS = 3

_OUTCOME: Mapping[CallState, CallOutcome] = {
    state: outcome for outcome, states in EXCLUSIVE.items() for state in states
}


def _today() -> Day:
    return datetime.now(IST).date()


async def _about(session: AsyncSession, query: DashboardQuery) -> CallSelection:
    if query.playbook:
        found(await find_playbook(session, query.playbook), "Playbook")
    return CallSelection(playbook=query.playbook, direction=query.direction)


async def attention(session: AsyncSession) -> Attention:
    today = _today()
    recent = Period(first=today - timedelta(days=_PACE_DAYS - 1), last=today)
    async with snapshot(session):
        requests = await trust_counts.waiting_requests(session)
        paces = await order_counts.pace(session, recent.first, recent.last)
        orders = await open_orders(session)
        estimates = [(row, _days_left(row, recent, today)) for row in paces]
        return Attention(
            requests=WaitingRequests(**requests._mapping),
            value_calls=await trust_counts.calls_with_unclear_value(session),
            unread_calls=await trust_counts.unread_calls(session),
            unknown_calls=await trust_counts.unknown_calls(session),
            message_problems=await trust_counts.message_problems(session),
            late_orders=orders.late,
            orders_due_today=orders.due_today,
            empty_products=await order_counts.empty_products(session),
            running_out=sorted(
                (
                    RunningOut(
                        id=row.id,
                        name=row.name,
                        unit=row.unit,
                        available=row.available,
                        days_left=days,
                    )
                    for row, days in estimates
                    if days is not None and row.available > 0 and days <= _SOON_DAYS
                ),
                key=lambda product: (product.days_left, product.name),
            ),
        )


def _days_left(row: AnyRow, period: Period, today: Day) -> int | None:
    """From what orders took a day. Days before the first order ever would make it look slow."""
    if row.order_days < _MIN_ORDER_DAYS:
        return None
    days = (min(period.last, today) - max(period.first, row.first_ever)).days + 1
    return int(row.available * days // row.taken)


async def call_figures(session: AsyncSession, query: DashboardQuery) -> CallFigures:
    first, last = query.first, query.last
    before = query.first_before, query.last_before
    async with snapshot(session):
        about = await _about(session, query)
        by_day = await call_counts.calls_by_day(session, about, query.first_before, last)
        path = await _path(session, about, first, last)
        orders = await order_counts.orders(session, about, first, last)
        waiting = await call_counts.open_requests(session, about, first, last)
        hours = await call_counts.incoming_by_hour(session, about, first, last)
        talk = await _talk(session, about, first, last)
        previous = PreviousCalls(
            days=[
                sum(row.calls for row in by_day if row.day == day)
                for day in _days_from(query.first_before, query.length)
            ],
            path=await _path(session, about, *before),
            orders=await order_counts.orders(session, about, *before),
            talk=await _talk(session, about, *before),
        )
    now = [row for row in by_day if row.day >= first]
    return CallFigures(
        respondents=RESPONDENTS,
        headline=_headline(path, orders, waiting),
        days=_by_outcome(now, first, query.length),
        path=path,
        orders=orders,
        waiting=waiting,
        incoming=_incoming(hours),
        talk=talk,
        previous=previous,
    )


def _headline(path: CallPath, orders: int, waiting: int) -> str:
    if path.calls == 0 and orders == 0:
        return "There were no calls."
    parts = [
        f"{_count(path.calls, 'call')}, {path.completed} completed.",
        f"{_count(orders, 'order')} approved." if orders else "No order was approved.",
    ]
    if waiting:
        verb = "waits" if waiting == 1 else "wait"
        parts.append(f"{_count(waiting, 'request')} from these calls still {verb} for a decision.")
    return " ".join(parts)


def _count(number: int, thing: str) -> str:
    return f"{number} {thing}" if number == 1 else f"{number} {thing}s"


async def _path(session: AsyncSession, about: CallSelection, first: Day, last: Day) -> CallPath:
    return CallPath(**(await call_counts.path(session, about, first, last))._mapping)


async def _talk(session: AsyncSession, about: CallSelection, first: Day, last: Day) -> Talk:
    row = await call_counts.talk(session, about, first, last)
    return Talk(
        calls=row.calls,
        minutes=round(row.total_ms / 60_000),
        median_seconds=round(row.median_ms / 1000) if row.calls >= MIN_FOR_AVERAGE else None,
    )


def _days_from(first: Day, length: int) -> Iterator[Day]:
    return (first + timedelta(days=number) for number in range(length))


def _by_outcome(calls: Sequence[AnyRow], first: Day, length: int) -> list[DayCalls]:
    counts: Counter[tuple[Day, CallOutcome]] = Counter()
    for row in calls:
        counts[row.day, _OUTCOME[row.state]] += row.calls
    return [
        DayCalls(
            date=day,
            completed=counts[day, CallOutcome.COMPLETED],
            ended_early=counts[day, CallOutcome.ENDED_EARLY],
            not_reached=counts[day, CallOutcome.NOT_REACHED],
            processing=counts[day, CallOutcome.PROCESSING],
        )
        for day in _days_from(first, length)
    ]


def _incoming(rows: Sequence[AnyRow]) -> IncomingCalls:
    hours = [HourCalls(**row._mapping) for row in rows]
    calls = sum(each.calls for each in hours)
    if calls < _MIN_FOR_HOURS:
        return IncomingCalls(calls=calls, hours=[], busiest=[])
    most = max(each.calls for each in hours)
    return IncomingCalls(
        calls=calls, hours=hours, busiest=[each for each in hours if each.calls == most]
    )


async def product_figures(session: AsyncSession, query: DashboardQuery) -> ProductFigures:
    async with snapshot(session):
        about = await _about(session, query)
        rows = await order_counts.most_ordered(
            session, about, query.first_before, query.first, query.last, _TOP_PRODUCTS
        )
        paces = await order_counts.pace(session, query.first, query.last, [row.id for row in rows])
    left = {row.id: _days_left(row, query, _today()) for row in paces}
    return ProductFigures(
        respondents=RESPONDENTS,
        items=[
            OrderedProduct(
                id=row.id,
                name=row.name,
                unit=row.unit,
                available=row.available,
                stock_unit=row.stock_unit,
                quantity=row.quantity,
                orders=row.orders,
                previous_quantity=row.previous_quantity,
                # Stock is kept in the product's own unit, so another one says nothing about it.
                days_left=left.get(row.id) if row.unit == row.stock_unit else None,
            )
            for row in rows
        ],
    )


async def finding_figures(
    session: AsyncSession, query: DashboardQuery, role: Role
) -> FindingFigures:
    async with snapshot(session):
        about = await _about(session, query)
        selection = about.model_copy(update={"first": query.first, "last": query.last})
        measured = await findings(session, await load_catalogue(session), selection, role)
    return FindingFigures(
        respondents=RESPONDENTS,
        items=sorted(measured, key=lambda finding: finding.sample_size, reverse=True),
    )


async def people_figures(session: AsyncSession, query: DashboardQuery) -> PeopleFigures:
    async with snapshot(session):
        about = await _about(session, query)
        best = await order_counts.best_customers(
            session, about, query.first_before, query.first, query.last, _TOP_PEOPLE
        )
        quiet = await order_counts.quiet_customers(session, query.first, _today(), _QUIET_PEOPLE)
        changes = await order_counts.new_and_stopped(
            session, query.first_before, query.last_before, query.first, query.last
        )
    return PeopleFigures(
        respondents=RESPONDENTS,
        best=[BestCustomer(**row._mapping) for row in best],
        quiet=QuietCustomers(
            count=quiet[0].of if quiet else 0,
            items=[
                QuietCustomer(
                    id=row.id,
                    name=row.name,
                    phone_last4=row.phone_last4,
                    may_be_called=row.may_be_called,
                    orders=row.orders,
                    last_ordered_on=row.last_ordered_on,
                    usual_gap_days=round(row.usual_gap),
                )
                for row in quiet
            ],
        ),
        **changes._mapping,
    )


async def quality_figures(
    session: AsyncSession, query: DashboardQuery, role: Role, settings: Settings
) -> QualityFigures:
    first, last = query.first, query.last
    async with snapshot(session):
        about = await _about(session, query)
        payloads = await trust_counts.changed_payloads(session, about, first, last)
        return QualityFigures(
            respondents=RESPONDENTS,
            now=await _quality(session, about, first, last),
            previous=await _quality(session, about, query.first_before, query.last_before),
            changed_fields=[
                ChangedField(field=field, requests=requests)
                for field, requests in Counter(
                    field for pair in payloads for field in changed_fields(*pair)
                ).most_common(_TOP_FIELDS)
            ],
            costs=Costs(
                calls_paise=await trust_counts.cost_of_calls(session, about, first, last),
                models_paise=await trust_counts.cost_of_models(session, about, first, last),
                spent_paise=await spent_paise(session),
                cap_paise=settings.spend_caps.for_one_business,
            )
            if role is Role.OWNER and (await business(session)).plan is Plan.FULL
            else None,
        )


async def _quality(
    session: AsyncSession, about: CallSelection, first: Day, last: Day
) -> QualityCounts:
    rows = await trust_counts.values_by_status(session, about, first, last)
    values = {row.status: row.values for row in rows}
    decided = await trust_counts.decisions(session, about, first, last)
    is_enough = decided.decided >= MIN_FOR_AVERAGE
    return QualityCounts(
        values=[ValueCount(status=status, values=values.get(status, 0)) for status in ValueStatus],
        approved=decided.approved,
        changed=decided.changed,
        decided=decided.decided,
        median_seconds_to_decide=round(decided.median_seconds) if is_enough else None,
    )


def changed_fields(before: object, after: object, name: str = "") -> set[str]:
    """The names of what differs. A line that was added or removed counts as its list."""
    if before == after:
        return set()
    if isinstance(before, dict) and isinstance(after, dict):
        keys = before.keys() | after.keys()
        return {
            field for key in keys for field in changed_fields(before.get(key), after.get(key), key)
        }
    if isinstance(before, list) and isinstance(after, list) and len(before) == len(after):
        pairs = zip(before, after, strict=True)
        return {field for pair in pairs for field in changed_fields(*pair, name)}
    return {name}

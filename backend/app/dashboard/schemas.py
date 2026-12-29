"""What the dashboard shows. Every share or average comes with the number it was made from."""

from datetime import date as Day
from datetime import timedelta
from typing import Self
from uuid import UUID

from pydantic import ConfigDict, Field, model_validator

from app.calls.models import Direction
from app.calls.selection import CallDay
from app.core.schemas import Schema, UtcDatetime
from app.evidence.models import ValueStatus
from app.results.schemas import Finding, Labelled

MAX_DAYS = 92


class Period(Schema):
    """Both days are included, and are days in India."""

    model_config = ConfigDict(validate_by_name=True)

    first: CallDay = Field(alias="from")
    last: CallDay = Field(alias="to")

    @model_validator(mode="after")
    def _has_a_sensible_length(self) -> Self:
        if self.last < self.first:
            raise ValueError("the first day must not be after the last day")
        if self.length > MAX_DAYS:
            raise ValueError(f"choose at most {MAX_DAYS} days")
        return self

    @property
    def length(self) -> int:
        return (self.last - self.first).days + 1

    @property
    def first_before(self) -> Day:
        """Where the period of the same length just before this one starts."""
        return self.first - timedelta(days=self.length)

    @property
    def last_before(self) -> Day:
        return self.first - timedelta(days=1)


class UnusedPeriod(Schema):
    """Still accepted from screens that send it, and without any effect."""

    first: CallDay | None = Field(default=None, alias="from")
    last: CallDay | None = Field(default=None, alias="to")


class DashboardQuery(Period):
    playbook: UUID | None = None
    direction: Direction | None = None


# 1. What needs somebody now


class WaitingRequests(Schema):
    count: int
    oldest_at: UtcDatetime | None


class StockItem(Schema):
    id: UUID
    name: str
    unit: str
    available: int


class RunningOut(StockItem):
    """An estimate: `days_left` is what is left at the pace of orders in the last 7 days.

    It is the same whatever days the dashboard shows. `days_left` of an ordered product differs: it
    uses the chosen days.
    """

    days_left: int


class Attention(Schema):
    """All of it as it is now, whatever days the dashboard shows."""

    requests: WaitingRequests
    value_calls: int
    """Calls with an unclear value that no request is built on."""
    unread_calls: int
    """Calls whose recording or answers could not be read. Nothing tries again by itself."""
    unknown_calls: int
    message_problems: int
    """Approved requests with a message that failed, or that may not have arrived."""
    late_orders: int
    orders_due_today: int
    """Neither is handed over yet."""
    empty_products: int
    running_out: list[RunningOut]


# 2 and 3. How the calls went, and when they came


class DayCalls(Schema):
    """The four exclude each other and add up to the calls attempted that day."""

    date: Day
    completed: int
    ended_early: int
    not_reached: int
    processing: int


class CallPath(Schema):
    """Calls at each step, not requests or orders, so no step has more than the one before it."""

    calls: int
    completed: int
    with_request: int
    with_approved_request: int
    with_order: int
    waiting: int
    """Of those with a request and none approved: how many still wait for a decision."""


class HourCalls(Schema):
    weekday: int
    """In India, from 1 for Monday to 7 for Sunday."""
    hour: int
    calls: int


class IncomingCalls(Schema):
    calls: int
    hours: list[HourCalls]
    """Only the hours with a call. Empty when there are too few calls to show a pattern."""
    busiest: list[HourCalls]
    """More than one when they are equal."""


class Talk(Schema):
    """Measured on the recordings, so ringing does not count."""

    calls: int
    minutes: int
    median_seconds: int | None
    """Only from five calls."""


class PreviousCalls(Schema):
    """As many days, just before the first one."""

    days: list[int]
    path: CallPath
    orders: int
    talk: Talk


class CallFigures(Labelled):
    headline: str
    days: list[DayCalls]
    """Every day of the period, also those without a call."""
    path: CallPath
    orders: int
    """Approved on these days, whenever the call was."""
    waiting: int
    """Requests from these calls that still wait."""
    incoming: IncomingCalls
    talk: Talk
    previous: PreviousCalls


# 4. What people want


class OrderedProduct(Schema):
    id: UUID
    name: str
    unit: str
    """What these orders were made in. Another unit of the same product is another row."""
    quantity: int
    orders: int
    previous_quantity: int
    available: int
    stock_unit: str
    days_left: int | None
    """An estimate, at the pace of the chosen days. None without orders on at least three days."""


class ProductFigures(Labelled):
    items: list[OrderedProduct]
    """Those in the most orders. Quantities cannot be ranked, because units differ."""


class FindingFigures(Labelled):
    items: list[Finding]


# 5. Whom to talk to


class Person(Schema):
    id: UUID
    name: str | None
    phone_last4: str
    may_be_called: bool
    orders: int
    last_ordered_on: Day


class BestCustomer(Person):
    previous_orders: int


class QuietCustomer(Person):
    usual_gap_days: int


class QuietCustomers(Schema):
    count: int
    items: list[QuietCustomer]


class PeopleFigures(Labelled):
    best: list[BestCustomer]
    quiet: QuietCustomers
    """From all orders ever, whatever the filters: an order on another playbook also counts."""
    new_callers: int
    previous_new_callers: int
    opt_outs: int
    previous_opt_outs: int


# 6. Whether to trust it, and what it costs


class ValueCount(Schema):
    status: ValueStatus
    values: int


class ChangedField(Schema):
    field: str
    requests: int


class QualityCounts(Schema):
    """`values` are of the calls on these days. Decisions count on the day they were made.

    So `approved` includes every order approved on these days, whenever the call was.
    """

    values: list[ValueCount]
    """All four states, also those with none."""
    approved: int
    changed: int
    """Approved with something else than what the call led to."""
    decided: int
    median_seconds_to_decide: int | None
    """Only from five decisions."""


class Costs(Schema):
    calls_paise: int
    models_paise: int
    spent_paise: int
    """All of it since the beginning, as the cap counts it."""
    cap_paise: int


class QualityFigures(Labelled):
    now: QualityCounts
    previous: QualityCounts
    changed_fields: list[ChangedField]
    costs: Costs | None
    """Only for owners. A business with only the free calls pays nothing, so it sees none."""
    """Only for the owner."""

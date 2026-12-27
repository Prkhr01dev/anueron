from datetime import date as Day
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import BeforeValidator, Field, NonNegativeInt, StringConstraints

from app.calls.models import Direction
from app.calls.selection import CallDay, DayRange
from app.commerce.models import OrderStage, StockReason
from app.core.imports import SheetText
from app.core.money import Paise, Rupees
from app.core.schemas import Schema, UtcDatetime
from app.core.search import SearchRequest
from app.core.text import OneLine
from app.notifications.models import NotificationStatus
from app.notifications.schemas import NotificationDetail
from app.runs.schemas import PlannedPerson

MAX_QUANTITY = 1_000_000


def _split_aliases(cell: object) -> list[str]:
    return [alias for alias in str(cell).split(";") if alias.strip()]


class ProductRow(Schema):
    name: SheetText
    aliases: Annotated[list[SheetText], Field(max_length=20), BeforeValidator(_split_aliases)] = (
        Field(default_factory=list)
    )
    unit: SheetText
    stock: Annotated[int, Field(ge=0, le=MAX_QUANTITY)]
    price: Rupees | None = None
    """For one unit."""


class ProductFilter(SearchRequest):
    id: list[UUID] = Field(default_factory=list, max_length=100)
    """Only these products. All of them when it is empty."""
    in_stock: bool | None = None


class OrderDue(StrEnum):
    """Of the orders that are not handed over: what was needed before today, or is today."""

    LATE = "late"
    TODAY = "today"


class OrderFilter(DayRange, SearchRequest):
    """`from`, `to` and `date` ask on which day in India the order was approved."""

    date: CallDay | None = None
    playbook: UUID | None = None
    direction: Direction | None = None
    product: UUID | None = None
    contact: UUID | None = None
    message_status: NotificationStatus | None = None
    """Orders with at least one message in this state."""
    stage: OrderStage | None = None
    due: OrderDue | None = None
    proposal: UUID | None = None
    """The order that came from this request, if it was approved."""


class ProductDetail(Schema):
    id: UUID
    name: str
    aliases: list[str]
    unit: str
    price_paise: int | None
    """For one unit. Null when nobody has said it."""
    available: int


class StockArrival(Schema):
    added: Annotated[int, Field(ge=1, le=MAX_QUANTITY)]
    seen_available: Annotated[int, Field(ge=0)]
    """The stock the person was looking at. If it changed since, or on a second click, it stops."""


class NewPrice(Schema):
    price: Rupees | None
    """For one unit, as people write it: "450.50". Null takes the price away."""
    seen_price_paise: Paise | None
    """The price the person was looking at. If somebody changed it since, it stops."""


class WaitingRequest(Schema):
    """An order for a product that nobody has decided yet."""

    proposal_id: UUID
    quantity: int | None
    contact: PlannedPerson | None
    """Null for a test call without a contact."""
    can_call: bool
    """They agreed to calls from an AI and did not ask us to stop."""
    created_at: UtcDatetime


class WaitingPeople(Schema):
    """All of them counted, and as many listed as one run takes."""

    count: int
    items: list[PlannedPerson]


class MovementDetail(Schema):
    id: UUID
    change: int
    reason: StockReason
    proposal_id: UUID | None
    """The approved request behind it. Absent for opening stock and for stock added by hand."""
    created_at: UtcDatetime


class OrderLineDetail(Schema):
    product_id: UUID
    product_name: str
    quantity: int
    unit: str


class OrderStepDetail(Schema):
    stage: OrderStage
    set_by: str
    created_at: UtcDatetime


class NewOrderStage(Schema):
    stage: OrderStage
    seen_steps: NonNegativeInt
    """How many steps the person saw. If somebody added one since, it stops."""


class OpenOrders(Schema):
    """Orders that are not handed over. `late` and `due_today` are parts of the first two."""

    to_prepare: int
    ready: int
    late: int
    due_today: int


class OrderDetail(Schema):
    id: UUID
    proposal_id: UUID
    call_id: UUID
    contact_id: UUID | None
    contact_name: str
    created_at: UtcDatetime
    """When it was approved."""
    approved_by: str
    needed_by: Day | None
    """The checked day from the call. Null when nobody named one, or it is unclear or deleted."""
    needed_by_unclear: bool
    """Something was said about the day, but a person must listen."""
    address: str | None
    """Where it should go, as a person approved it. Null when nobody said, or it was deleted."""
    stage: OrderStage
    steps: list[OrderStepDetail]
    """What people said about its progress, the oldest first. Empty for a new order."""
    lines: list[OrderLineDetail]
    notifications: list[NotificationDetail]


SpokenName = Annotated[OneLine, StringConstraints(max_length=200)]


class LookupRequest(Schema):
    names: Annotated[list[SpokenName], Field(min_length=1, max_length=10)]
    business: UUID | None = None
    """The agent variable we set when the call began. Needed once there are several businesses."""


class ProductMatch(Schema):
    """All a caller may learn about stock: never a quantity or an ID."""

    name: str
    unit: str
    price: str | None
    """For one unit, as the owner entered it. Null: only the manager can tell it."""
    in_stock: bool


class LookupResult(Schema):
    spoken: str
    matches: list[ProductMatch]

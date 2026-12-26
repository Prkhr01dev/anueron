from typing import Annotated
from uuid import UUID

from pydantic import BeforeValidator, Field, StringConstraints

from app.calls.models import Direction
from app.calls.selection import CallDay, DayRange
from app.commerce.models import StockReason
from app.core.imports import SheetText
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


class ProductFilter(SearchRequest):
    id: list[UUID] = Field(default_factory=list, max_length=100)
    """Only these products. All of them when it is empty."""
    in_stock: bool | None = None


class OrderFilter(DayRange, SearchRequest):
    """`from`, `to` and `date` ask on which day in India the order was approved."""

    date: CallDay | None = None
    playbook: UUID | None = None
    direction: Direction | None = None
    product: UUID | None = None
    contact: UUID | None = None
    message_status: NotificationStatus | None = None
    """Orders with at least one message in this state."""


class ProductDetail(Schema):
    id: UUID
    name: str
    aliases: list[str]
    unit: str
    available: int


class StockArrival(Schema):
    added: Annotated[int, Field(ge=1, le=MAX_QUANTITY)]
    seen_available: Annotated[int, Field(ge=0)]
    """The stock the person was looking at. If it changed since, or on a second click, it stops."""


class WaitingRequest(Schema):
    """An order for a product that nobody has decided yet."""

    proposal_id: UUID
    quantity: int | None
    contact: PlannedPerson | None
    """Null for a test call without a contact."""
    can_call: bool
    """They agreed to calls from an AI and did not ask us to stop."""
    created_at: UtcDatetime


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


class OrderDetail(Schema):
    id: UUID
    proposal_id: UUID
    contact_name: str | None
    created_at: UtcDatetime
    lines: list[OrderLineDetail]
    notifications: list[NotificationDetail]


SpokenName = Annotated[OneLine, StringConstraints(max_length=200)]


class LookupRequest(Schema):
    names: Annotated[list[SpokenName], Field(min_length=1, max_length=10)]
    business: UUID | None = None
    """The agent variable we set when the call began. Needed once there are several businesses."""


class ProductMatch(Schema):
    """All a caller may learn about stock: never a quantity, an ID or a price."""

    name: str
    unit: str
    in_stock: bool


class LookupResult(Schema):
    spoken: str
    matches: list[ProductMatch]

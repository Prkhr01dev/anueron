from typing import Annotated
from uuid import UUID

from pydantic import BeforeValidator, Field, StringConstraints

from app.calls.selection import CallDay
from app.commerce.models import StockReason
from app.core.csv_import import SheetText
from app.core.schemas import Schema, UtcDatetime
from app.core.search import SearchRequest
from app.core.text import OneLine
from app.notifications.models import NotificationStatus
from app.notifications.schemas import NotificationDetail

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
    in_stock: bool | None = None


class OrderFilter(SearchRequest):
    date: CallDay | None = None
    """The day in India on which the order was approved."""
    message_status: NotificationStatus | None = None
    """Orders with at least one message in this state."""


class ProductDetail(Schema):
    id: UUID
    name: str
    aliases: list[str]
    unit: str
    available: int


class MovementDetail(Schema):
    id: UUID
    change: int
    reason: StockReason
    proposal_id: UUID | None
    """The approved request behind it. Absent for opening stock."""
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


class ProductMatch(Schema):
    """All a caller may learn about stock: never a quantity, an ID or a price."""

    name: str
    unit: str
    in_stock: bool


class LookupResult(Schema):
    spoken: str
    matches: list[ProductMatch]

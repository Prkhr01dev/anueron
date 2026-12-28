import re
from datetime import date as Day
from enum import StrEnum
from typing import Annotated, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    BeforeValidator,
    Field,
    NonNegativeInt,
    StringConstraints,
    model_validator,
)

from app.calls.models import Direction
from app.calls.selection import CallDay, DayRange
from app.commerce.models import DispatchWay, OrderStage, StockReason
from app.core.imports import SheetText
from app.core.money import Charge, Paise, Rupees
from app.core.phone import without_phone
from app.core.schemas import Schema, UtcDatetime
from app.core.search import SearchRequest
from app.core.text import OneLine
from app.notifications.models import NotificationStatus
from app.notifications.schemas import NotificationDetail
from app.playbooks.spec import MAX_ADDRESS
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
    price_paise: int | None
    """What one unit costs in the catalogue today. A bill keeps its own prices."""


class OrderStepDetail(Schema):
    stage: OrderStage
    set_by: str
    created_at: UtcDatetime


PlainName = Annotated[OneLine, StringConstraints(max_length=80), AfterValidator(without_phone)]
PlateNumber = Annotated[
    OneLine, StringConstraints(max_length=20, to_upper=True), AfterValidator(without_phone)
]


class HowItLeft(Schema):
    way: DispatchWay
    vehicle: PlainName | None = None
    """What it is, such as "Tata Ace"."""
    vehicle_number: PlateNumber | None = None
    driver: PlainName | None = None
    supervisor: PlainName
    """Who is responsible for sending it."""

    @model_validator(mode="after")
    def _details_fit(self) -> Self:
        given = [self.vehicle, self.vehicle_number, self.driver]
        if self.way is DispatchWay.VEHICLE and None in given:
            raise ValueError("needs the vehicle, its number and the driver")
        if self.way is DispatchWay.COLLECTED and any(given):
            raise ValueError("the customer collected it, so there is no vehicle or driver")
        return self


class DispatchDetail(HowItLeft):
    set_by: str
    created_at: UtcDatetime


class NewDispatch(HowItLeft):
    seen_dispatches: NonNegativeInt
    """How many the person saw. If somebody added one since, it stops."""


class EarlierVehicle(Schema):
    vehicle: str
    vehicle_number: str


class DispatchSuggestions(Schema):
    """What the business typed lately, the newest first."""

    vehicles: list[EarlierVehicle]
    drivers: list[str]
    supervisors: list[str]


class NewOrderStage(Schema):
    stage: OrderStage
    dispatch: HowItLeft | None = None
    """How it left. An order is handed over only with this, and nothing else takes it."""
    seen_steps: NonNegativeInt
    """How many steps the person saw. If somebody added one since, it stops."""


class LinePrice(Schema):
    product_id: UUID
    price: Rupees


def _own_phone(text: str) -> str:
    if not re.fullmatch(r"\+?[0-9][0-9 -]{5,18}", text):
        raise ValueError("must be a phone number")
    return text


def _gstin(text: str) -> str:
    if not re.fullmatch(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]", text):
        raise ValueError("must be a GSTIN of 15 letters and digits")
    return text


class SellerDetails(Schema):
    """What the business prints about itself, beside its name."""

    seller_address: Annotated[OneLine, StringConstraints(max_length=MAX_ADDRESS)] | None = None
    seller_phone: Annotated[OneLine, AfterValidator(_own_phone)] | None = None
    seller_gstin: (
        Annotated[OneLine, StringConstraints(to_upper=True), AfterValidator(_gstin)] | None
    ) = None


class NewBill(SellerDetails):
    prices: Annotated[list[LinePrice], Field(min_length=1, max_length=50)]
    """One for each product of the order."""
    delivery: Charge
    discount: Charge
    """Off the goods, for the whole bill."""
    note: (
        Annotated[OneLine, StringConstraints(max_length=200), AfterValidator(without_phone)] | None
    ) = None
    seen_bills: NonNegativeInt
    """How many the person saw. A second click, or a colleague's bill, stops it."""


class BillBrief(Schema):
    id: UUID
    number: str
    """Such as "2026-27/0014"."""
    created_at: UtcDatetime
    total_paise: int


class BillLineDetail(Schema):
    product_id: UUID
    product_name: str
    quantity: int
    unit: str
    price_paise: int
    amount_paise: int


class BillDetail(BillBrief, SellerDetails):
    order_id: UUID
    seller: str
    customer: str
    address: str | None
    """As on the order. Null when nobody said, or it was deleted."""
    created_by: str
    is_replaced: bool
    """A later bill for the same order counts instead."""
    lines: list[BillLineDetail]
    goods_paise: int
    discount_paise: int
    delivery_paise: int
    note: str | None
    dispatch: DispatchDetail | None
    """Only while the order is handed over."""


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
    dispatch: DispatchDetail | None
    """The last one that was typed, also after the order was taken back."""
    dispatches: int
    bills: list[BillBrief]
    """The oldest first. The last one counts."""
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

"""What approving an order or a stock change does. Runs inside the approval's transaction."""

from collections.abc import Callable, Sequence
from typing import Annotated, Protocol
from uuid import UUID

from pydantic import AfterValidator, Field, StringConstraints
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import Proposal
from app.actions.registry import Effect, Preview
from app.commerce import repository
from app.commerce.models import Order, OrderLine, Product, StockMovement, StockReason
from app.commerce.schemas import MAX_QUANTITY
from app.core.db import JsonObject
from app.core.errors import Conflict, InvalidInput
from app.core.ids import new_id
from app.core.schemas import Schema
from app.core.text import OneLine
from app.core.transactions import add_first
from app.evidence.schemas import LineItem
from app.playbooks.spec import MAX_ADDRESS


class _ForProduct(Protocol):
    @property
    def product_id(self) -> UUID: ...


def _one_line_per_product[T: _ForProduct](items: list[T]) -> list[T]:
    if len({item.product_id for item in items}) != len(items):
        raise ValueError("each product may appear only once")
    return items


def _not_zero(change: int) -> int:
    if change == 0:
        raise ValueError("must not be zero")
    return change


class OrderItem(Schema):
    product_id: UUID
    quantity: Annotated[int, Field(ge=1, le=MAX_QUANTITY)]


class StockChange(Schema):
    product_id: UUID
    change: Annotated[int, Field(ge=-MAX_QUANTITY, le=MAX_QUANTITY), AfterValidator(_not_zero)]


class CreateOrderInput(Schema):
    items: Annotated[
        list[OrderItem], Field(min_length=1, max_length=50), AfterValidator(_one_line_per_product)
    ]
    address: Annotated[OneLine, StringConstraints(max_length=MAX_ADDRESS)] | None = None
    """Kept in the approved request, not with the order, so that a deletion can clear it."""

    @property
    def changes(self) -> dict[UUID, int]:
        return {item.product_id: -item.quantity for item in self.items}


class AdjustStockInput(Schema):
    items: Annotated[
        list[StockChange], Field(min_length=1, max_length=50), AfterValidator(_one_line_per_product)
    ]

    @property
    def changes(self) -> dict[UUID, int]:
        return {item.product_id: item.change for item in self.items}


async def describe_orders(
    session: AsyncSession, orders: Sequence[CreateOrderInput]
) -> list[str | None]:
    return await _describe(session, [order.changes for order in orders], lambda n: f"× {-n}")


async def describe_adjustments(
    session: AsyncSession, adjustments: Sequence[AdjustStockInput]
) -> list[str | None]:
    return await _describe(session, [item.changes for item in adjustments], lambda n: f"{n:+}")


async def _describe(
    session: AsyncSession, every: Sequence[dict[UUID, int]], amount: Callable[[int], str]
) -> list[str | None]:
    wanted = {product_id for changes in every for product_id in changes}
    products = await repository.products_by_id(session, wanted)
    return [
        ", ".join(
            f"{products[product_id].name} {amount(change)} {products[product_id].unit}"
            for product_id, change in changes.items()
        )
        if changes.keys() <= products.keys()
        else None
        for changes in every
    ]


def propose_order(values: Sequence[object]) -> JsonObject:
    return {
        "items": [
            {"product_id": _id(line), "quantity": line.item_quantity} for line in _lines(values)
        ]
    }


def propose_adjustment(values: Sequence[object]) -> JsonObject:
    """People say how many, but not reliably whether stock went up or down. A person says that."""
    return {"items": [{"product_id": _id(line), "change": None} for line in _lines(values)]}


def _lines(values: Sequence[object]) -> list[LineItem]:
    return [LineItem.model_validate(value) for value in values]


def _id(line: LineItem) -> str | None:
    return str(line.item_id) if line.item_id else None


async def preview_order(
    session: AsyncSession, proposal: Proposal, order: CreateOrderInput
) -> Preview:
    preview = await _preview(session, order.changes)
    if await repository.has_similar_proposal(session, proposal, order.changes):
        warning = "Possible duplicate: this contact has a similar order within 24 hours."
        return Preview(effects=preview.effects, warnings=[*preview.warnings, warning])
    return preview


async def preview_adjustment(
    session: AsyncSession, _: Proposal, adjustment: AdjustStockInput
) -> Preview:
    return await _preview(session, adjustment.changes)


async def create_order(session: AsyncSession, approval_id: UUID, data: CreateOrderInput) -> None:
    products = await _move_stock(session, approval_id, data.changes, StockReason.ORDER)
    order = Order(id=new_id(), approval_id=approval_id)
    lines = [
        OrderLine(
            order_id=order.id,
            product_id=item.product_id,
            quantity=item.quantity,
            unit=products[item.product_id].unit,
        )
        for item in data.items
    ]
    await add_first(session, order)
    session.add_all(lines)


async def adjust_stock(session: AsyncSession, approval_id: UUID, data: AdjustStockInput) -> None:
    await _move_stock(session, approval_id, data.changes, StockReason.ADJUSTMENT)


async def _preview(session: AsyncSession, changes: dict[UUID, int]) -> Preview:
    products = await _products(session, changes)
    return Preview(
        effects=[
            Effect(
                item_id=product_id,
                label=products[product_id].name,
                unit=products[product_id].unit,
                before=products[product_id].available,
                after=products[product_id].available + change,
            )
            for product_id, change in changes.items()
        ],
        warnings=_shortages(products, changes),
    )


async def _move_stock(
    session: AsyncSession, approval_id: UUID, changes: dict[UUID, int], reason: StockReason
) -> dict[UUID, Product]:
    products = await _products(session, changes, lock=True)
    if shortages := _shortages(products, changes):
        raise Conflict(
            f"Nothing was approved, because there is too little stock. {' '.join(shortages)}"
            " Add stock or change the amount first."
        )
    session.add_all(
        StockMovement(product_id=product_id, change=change, reason=reason, approval_id=approval_id)
        for product_id, change in changes.items()
    )
    return products


async def _products(
    session: AsyncSession, changes: dict[UUID, int], *, lock: bool = False
) -> dict[UUID, Product]:
    products = await repository.products_by_id(session, changes, lock=lock)
    if len(products) != len(changes):
        raise InvalidInput("items: one of these is no longer in your products")
    return products


def _shortages(products: dict[UUID, Product], changes: dict[UUID, int]) -> list[str]:
    return [
        f"{product.name}: only {product.available} {product.unit} available."
        for product in products.values()
        if product.available + changes[product.id] < 0
    ]

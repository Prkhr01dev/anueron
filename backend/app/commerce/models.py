from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.actions.models import approved_decision, approved_foreign_key
from app.core.db import Base, Entity, enum_type


class StockReason(StrEnum):
    OPENING_STOCK = "opening_stock"
    ORDER = "order"
    ADJUSTMENT = "adjustment"


class OrderStage(StrEnum):
    """How far an approved order is. A person says so; stock and messages do not depend on it."""

    TO_PREPARE = "to_prepare"
    READY = "ready"
    HANDED_OVER = "handed_over"


class DispatchWay(StrEnum):
    VEHICLE = "vehicle"
    COLLECTED = "collected"
    """The customer fetched it."""


class Product(Entity, Base):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("business_id", "name"),
        CheckConstraint("available >= 0", name="available_not_negative"),
        CheckConstraint("price_paise > 0", name="price_positive"),
    )

    name: Mapped[str]
    aliases: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    unit: Mapped[str]
    # For one unit. Null when nobody has said it, which is never the same as free.
    price_paise: Mapped[int | None]
    # Read-only: a trigger adds each stock movement and rejects any other write.
    available: Mapped[int] = mapped_column(server_default="0")
    is_public_demo: Mapped[bool] = mapped_column(default=False)


class Order(Entity, Base):
    """Append-only, like its lines: changing an order needs a new approval."""

    __tablename__ = "orders"
    __table_args__ = (approved_foreign_key(), Index(None, "created_at"))

    approval_id: Mapped[UUID] = mapped_column(unique=True)
    approval_decision: Mapped[str] = approved_decision()


class OrderLine(Entity, Base):
    __tablename__ = "order_lines"
    __table_args__ = (
        UniqueConstraint("order_id", "product_id"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
    )

    order_id: Mapped[UUID] = mapped_column(ForeignKey("orders.id"))
    product_id: Mapped[UUID] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[int]
    unit: Mapped[str]


class OrderStep(Entity, Base):
    """What a person said about an order's progress. Append-only; the last one counts.

    An order without any is still to prepare. Undoing a wrong step is a new one.
    """

    __tablename__ = "order_steps"
    __table_args__ = (
        # Two people who saw the same last step cannot both add the next one.
        UniqueConstraint("order_id", "number"),
        CheckConstraint("number > 0", name="number_positive"),
        CheckConstraint("number > 1 OR stage <> 'to_prepare'", name="first_moves_on"),
    )

    order_id: Mapped[UUID] = mapped_column(ForeignKey("orders.id"))
    number: Mapped[int]
    stage: Mapped[OrderStage] = mapped_column(enum_type(OrderStage))
    set_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)


class Dispatch(Entity, Base):
    """How a handed-over order left, as a person typed it. Append-only; the last one counts."""

    __tablename__ = "dispatches"
    __table_args__ = (
        UniqueConstraint("order_id", "number"),
        CheckConstraint("number > 0", name="number_positive"),
        CheckConstraint(
            "num_nonnulls(vehicle, vehicle_number, driver) "
            "= CASE WHEN way = 'vehicle' THEN 3 ELSE 0 END",
            name="vehicle_has_details",
        ),
    )

    order_id: Mapped[UUID] = mapped_column(ForeignKey("orders.id"))
    number: Mapped[int]
    way: Mapped[DispatchWay] = mapped_column(enum_type(DispatchWay))
    vehicle: Mapped[str | None]
    vehicle_number: Mapped[str | None]
    driver: Mapped[str | None]
    supervisor: Mapped[str]
    set_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)


class Bill(Entity, Base):
    """What a person charged for an order. Append-only; a corrected bill is a new one.

    The customer's name and address are read from the order, so that a deletion clears them here.
    """

    __tablename__ = "bills"
    __table_args__ = (
        # Rows never go, so the numbers of a year have no gap.
        UniqueConstraint("business_id", "year", "number"),
        CheckConstraint("number > 0", name="number_positive"),
        CheckConstraint("delivery_paise >= 0", name="delivery_not_negative"),
        CheckConstraint("discount_paise >= 0", name="discount_not_negative"),
    )

    order_id: Mapped[UUID] = mapped_column(ForeignKey("orders.id"), index=True)
    # The Indian financial year by its first half: 2026 is April 2026 to March 2027.
    year: Mapped[int]
    number: Mapped[int]
    # The name on the day. Renaming the business must not change a bill that was given out.
    seller: Mapped[str]
    # The business's own, as it wants them printed. The next bill starts with the last ones.
    seller_address: Mapped[str | None]
    seller_phone: Mapped[str | None]
    seller_gstin: Mapped[str | None]
    note: Mapped[str | None]
    delivery_paise: Mapped[int]
    discount_paise: Mapped[int]
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)


class BillLine(Entity, Base):
    """The price of one unit. The product and quantity are the order's own."""

    __tablename__ = "bill_lines"
    __table_args__ = (
        UniqueConstraint("bill_id", "order_line_id"),
        CheckConstraint("price_paise > 0", name="price_positive"),
    )

    bill_id: Mapped[UUID] = mapped_column(ForeignKey("bills.id"))
    order_line_id: Mapped[UUID] = mapped_column(ForeignKey("order_lines.id"), index=True)
    price_paise: Mapped[int]


class StockMovement(Entity, Base):
    """The stock ledger. Append-only; inserting a row updates `products.available`."""

    __tablename__ = "stock_movements"
    __table_args__ = (
        approved_foreign_key(),
        UniqueConstraint("approval_id", "product_id"),
        Index(
            "uq_stock_movements_one_opening",
            "product_id",
            unique=True,
            postgresql_where=text("imported_by IS NOT NULL"),
        ),
        CheckConstraint("change <> 0", name="change_not_zero"),
        CheckConstraint(
            "num_nonnulls(approval_id, imported_by, entered_by) = 1", name="one_authority"
        ),
        CheckConstraint(
            "entered_by IS NULL OR (reason = 'adjustment' AND change > 0)",
            name="entered_is_arrival",
        ),
        CheckConstraint(
            "(reason = 'opening_stock') = (imported_by IS NOT NULL)", name="import_is_opening_stock"
        ),
        CheckConstraint(
            "reason = 'adjustment' OR (change > 0) = (reason = 'opening_stock')",
            name="change_sign_fits_reason",
        ),
    )

    product_id: Mapped[UUID] = mapped_column(ForeignKey("products.id"), index=True)
    change: Mapped[int]
    reason: Mapped[StockReason] = mapped_column(enum_type(StockReason))
    approval_id: Mapped[UUID | None]
    approval_decision: Mapped[str] = approved_decision()
    imported_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    # Stock that arrived, typed in by a person. No call has a part in it.
    entered_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), index=True)

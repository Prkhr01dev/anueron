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

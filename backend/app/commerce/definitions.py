from app.actions.registry import ActionDefinition
from app.commerce import fulfilment
from app.commerce.repository import asks_for
from app.core.fields import FieldType

COMMERCE_ACTIONS = (
    ActionDefinition(
        "create_order",
        "Creates an order for products from the catalogue and reserves their stock.",
        FieldType.LINE_ITEMS,
        "order.approved",
        fulfilment.CreateOrderInput,
        lambda order: list(order.changes.values()),
        fulfilment.propose_order,
        fulfilment.describe_orders,
        fulfilment.preview_order,
        fulfilment.create_order,
        asks_for,
        {"address": FieldType.ADDRESS},
    ),
    ActionDefinition(
        "adjust_stock",
        "Adds to or takes from the stock of products in the catalogue.",
        FieldType.LINE_ITEMS,
        "stock.approved",
        fulfilment.AdjustStockInput,
        lambda adjustment: list(adjustment.changes.values()),
        fulfilment.propose_adjustment,
        fulfilment.describe_adjustments,
        fulfilment.preview_adjustment,
        fulfilment.adjust_stock,
        asks_for,
    ),
)

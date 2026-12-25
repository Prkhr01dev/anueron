from app.actions.registry import ActionDefinition
from app.commerce import fulfilment
from app.core.fields import FieldType

COMMERCE_ACTIONS = (
    ActionDefinition(
        "create_order",
        FieldType.LINE_ITEMS,
        "order.approved",
        fulfilment.CreateOrderInput,
        lambda order: list(order.changes.values()),
        fulfilment.propose_order,
        fulfilment.describe_orders,
        fulfilment.preview_order,
        fulfilment.create_order,
    ),
    ActionDefinition(
        "adjust_stock",
        FieldType.LINE_ITEMS,
        "stock.approved",
        fulfilment.AdjustStockInput,
        lambda adjustment: list(adjustment.changes.values()),
        fulfilment.propose_adjustment,
        fulfilment.describe_adjustments,
        fulfilment.preview_adjustment,
        fulfilment.adjust_stock,
    ),
)

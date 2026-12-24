"""The one place that knows every action, so the core never has to import commerce."""

from app.actions.definitions import CALL_ACTIONS
from app.actions.registry import ActionRegistry
from app.commerce.definitions import COMMERCE_ACTIONS


def all_actions() -> ActionRegistry:
    return ActionRegistry([*CALL_ACTIONS, *COMMERCE_ACTIONS])

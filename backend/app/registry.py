"""The one place that knows commerce, so the core never has to import it."""

from app.actions.definitions import CALL_ACTIONS
from app.actions.registry import ActionRegistry
from app.commerce.definitions import COMMERCE_ACTIONS
from app.commerce.matching import match_product
from app.evidence.extraction import MatchItem

MATCH_ITEM: MatchItem = match_product


def all_actions() -> ActionRegistry:
    return ActionRegistry([*CALL_ACTIONS, *COMMERCE_ACTIONS])

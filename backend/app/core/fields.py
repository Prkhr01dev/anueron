from enum import StrEnum


class FieldType(StrEnum):
    """What a playbook can ask for, and so what an action can accept."""

    TEXT = "text"
    NUMBER = "number"
    CHOICE = "choice"
    DATE = "date"
    LINE_ITEMS = "line_items"

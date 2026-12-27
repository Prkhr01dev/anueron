from enum import StrEnum


class FieldType(StrEnum):
    """What a playbook can ask for, and so what an action can accept."""

    TEXT = "text"
    NUMBER = "number"
    CHOICE = "choice"
    DATE = "date"
    LINE_ITEMS = "line_items"
    ADDRESS = "address"


PERSONAL = frozenset({FieldType.ADDRESS})
"""Answers that point at one person. They reach only staff who handle the call, never a demo
visitor, a file, a figure, a grouping or a message (SECURITY D7)."""

from enum import StrEnum

from app.core.imports import RowError
from app.core.schemas import Schema


class FileKind(StrEnum):
    CONTACTS = "contacts"
    PRODUCTS = "products"


class MatchedBy(StrEnum):
    NAME = "name"
    CELLS = "cells"  # every filled cell is a phone number
    MODEL = "model"  # only a suggestion, and shown as one


class ReadColumn(Schema):
    name: str
    field: str | None
    how: MatchedBy | None


class ReadRow(Schema):
    row: int
    cells: list[str]
    """One for each column, exactly as the file has them."""


class FileReading(Schema):
    """What a file seems to hold. Nothing is saved, and a person can change every column."""

    kind: FileKind
    columns: list[ReadColumn]
    rows: list[ReadRow]
    errors: list[RowError]
    """Rows that could not be read at all."""
    notes: list[str]
    """What was left out or needs a look."""
    unread_reason: str | None
    """Why there are no rows, when reading them would have been a guess."""

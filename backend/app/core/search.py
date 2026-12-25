"""Search over a whole list, not only the page on screen."""

from collections.abc import Sequence
from typing import Annotated, Any

from pydantic import StringConstraints
from sqlalchemy import ColumnElement, or_
from sqlalchemy.orm import InstrumentedAttribute

from app.core.paging import PageRequest
from app.core.text import OneLine

SearchText = Annotated[OneLine, StringConstraints(max_length=100)]


class SearchRequest(PageRequest):
    q: SearchText | None = None


def mentions(
    q: str | None, *columns: ColumnElement[Any] | InstrumentedAttribute[Any]
) -> Sequence[ColumnElement[bool]]:
    """Rows where any column holds the text. Its `%` and `_` stand for themselves."""
    return [or_(*(column.icontains(q, autoescape=True) for column in columns))] if q else []

"""Asks the model about columns that no rule recognised. A person confirms what it says."""

import asyncio
import re
from collections import Counter
from collections.abc import Sequence
from itertools import islice
from typing import Annotated, Any, Literal

from pydantic import Field, create_model

from app.core.db import JsonObject
from app.core.external import ExternalFailure
from app.core.logging import log_event
from app.core.prompts import read_prompt
from app.evidence.phones import without_phone_numbers
from app.files.columns import Table
from app.files.kinds import FIELDS
from app.files.schemas import FileKind, MatchedBy, ReadColumn
from app.sarvam.chat import LanguageModels
from app.sarvam.strict import StrictShape
from app.sarvam.usage import Purpose

PROMPT = read_prompt("match_columns.v1")
# Somebody is waiting for the page. Without an answer they choose the columns themselves.
SECONDS = 20
_SHAPES = 3
_NO_FIELD = "none"
_LONGEST_NAME = 60
_LONGEST_SHAPE = 30


class _Match(StrictShape):
    id: str
    field: str


class _Matches(StrictShape):
    columns: list[_Match]


async def suggest_columns(
    models: LanguageModels, table: Table, kind: FileKind
) -> Sequence[ReadColumn]:
    """The same columns, some of them with a suggested field."""
    taken = {column.field for column in table.columns}
    open_fields = {
        name: field.meaning
        for name, field in FIELDS[kind].items()
        if field.meaning and name not in taken
    }
    unknown = [index for index, column in enumerate(table.columns) if column.field is None]
    # Names that nobody recognises at all may be the first row of a list without column names.
    if not (open_fields and unknown and table.is_named):
        return table.columns
    # In a thread, because names and cells can be very long.
    asked = await asyncio.to_thread(_asked, table, unknown, open_fields)
    try:
        async with asyncio.timeout(SECONDS):
            answer = await models.write_json(
                _answer_shape(list(open_fields)),
                PROMPT.text,
                asked,
                Purpose(PROMPT.version),
            )
    except (ExternalFailure, TimeoutError) as error:
        code = error.code if isinstance(error, ExternalFailure) else "timeout"
        log_event("file.columns_not_suggested", reason=code)
        return table.columns
    matches = _accepted(answer, unknown)
    return [
        ReadColumn(name=column.name, field=matches[index], how=MatchedBy.MODEL)
        if index in matches
        else column
        for index, column in enumerate(table.columns)
    ]


def _answer_shape(fields: Sequence[str]) -> type[_Matches]:
    """Only the open fields are allowed, so an answer that names another one is refused."""
    choice: Any = Literal[(*fields, _NO_FIELD)]
    match = create_model("Match", __base__=_Match, field=(choice, ...))
    columns = Annotated[list[match], Field(max_length=200)]
    return create_model("Matches", __base__=_Matches, columns=(columns, ...))


def _asked(table: Table, unknown: Sequence[int], fields: dict[str, str]) -> JsonObject:
    """Column names and the shapes of a few cells. What the cells say stays here."""
    return {
        "fields": fields,
        "columns": [
            {
                "id": f"c{index}",
                "name": without_phone_numbers(table.columns[index].name)[:_LONGEST_NAME],
                "shapes": _shapes([row.cells[index] for row in table.rows]),
            }
            for index in unknown
        ],
    }


def _shapes(cells: Sequence[str]) -> list[str]:
    different = dict.fromkeys(shape_of(cell) for cell in cells if cell)
    return list(islice(different, _SHAPES))


def shape_of(text: str) -> str:
    """Letters become one sign for each word, and every digit becomes 9."""
    shape = re.sub(r"\d", "9", text)
    shape = re.sub(r"[\u0900-\u097f\u200c\u200d]+", "अ", shape)
    return re.sub(r"[^\W\d_अ]+", "A", shape)[:_LONGEST_SHAPE]


def _accepted(answer: _Matches, unknown: Sequence[int]) -> dict[int, str]:
    """A field given to two columns, or a column that was not asked about, counts for nothing."""
    indexes = {f"c{index}": index for index in unknown}
    given = [
        (indexes[match.id], match.field)
        for match in answer.columns
        if match.field != _NO_FIELD and match.id in indexes
    ]
    fields = Counter(field for _, field in given)
    columns = Counter(index for index, _ in given)
    return {index: field for index, field in given if fields[field] == 1 and columns[index] == 1}

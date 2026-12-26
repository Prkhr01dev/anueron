"""Reads an uploaded CSV into rows. What a good row is, `core/imports.py` decides."""

import csv
import io
from http import HTTPStatus
from typing import Annotated

from fastapi import Depends, Request
from starlette.exceptions import HTTPException

from app.core.errors import InvalidInput
from app.core.imports import CheckedRows, RowError, check_row_count, check_rows
from app.core.schemas import Schema


async def _csv_body(request: Request) -> bytes:
    if request.headers.get("content-type", "").partition(";")[0].strip().lower() != "text/csv":
        raise HTTPException(HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
    return await request.body()


CsvBody = Annotated[bytes, Depends(_csv_body)]


def read_csv[T: Schema](body: bytes, model: type[T]) -> CheckedRows[T]:
    header, *lines = read_lines(body)
    columns = _checked_columns(header[1], model)
    check_row_count(len(lines))
    too_long = [
        RowError(row=number, reason="has more cells than the header")
        for number, cells in lines
        if len(cells) > len(columns)
    ]
    checked = check_rows(
        (
            (number, dict(zip(columns, cells, strict=False)))
            for number, cells in lines
            if len(cells) <= len(columns)
        ),
        model,
    )
    return CheckedRows(checked.valid, [*too_long, *checked.errors])


def read_lines(body: bytes) -> list[tuple[int, list[str]]]:
    """Every line that is not blank, with its number."""
    try:
        text = body.decode("utf-8-sig")
        lines = list(enumerate(csv.reader(io.StringIO(text, newline=""), strict=True), start=1))
    except UnicodeDecodeError:
        raise InvalidInput("The file is not UTF-8. In Excel, save it as 'CSV UTF-8'.") from None
    except csv.Error:
        raise InvalidInput("The file is not valid CSV. Check for an unclosed quote.") from None
    filled = [(number, cells) for number, cells in lines if any(cell.strip() for cell in cells)]
    if not filled:
        raise InvalidInput("The file is empty.")
    return filled


def _checked_columns(header: list[str], model: type[Schema]) -> list[str]:
    columns = [name.strip().lower() for name in header]
    required = {name for name, field in model.model_fields.items() if field.is_required()}
    known = set(model.model_fields)
    if len(set(columns)) != len(columns) or not required <= set(columns) <= known:
        optional = ", ".join(name for name in model.model_fields if name not in required)
        raise InvalidInput(
            f"The first row must name each column once: {', '.join(sorted(required))}"
            f" and optionally {optional}."
        )
    return columns

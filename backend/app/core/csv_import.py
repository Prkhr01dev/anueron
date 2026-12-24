"""Reads an uploaded CSV into one model per row. Good rows are kept; bad ones are explained."""

import csv
import io
from collections.abc import Callable, Hashable, Iterable, Sequence
from dataclasses import dataclass
from http import HTTPStatus
from typing import Annotated

from fastapi import Depends, Request
from pydantic import AfterValidator, StringConstraints, ValidationError
from starlette.exceptions import HTTPException

from app.core.errors import InvalidInput, describe_validation
from app.core.schemas import Schema
from app.core.text import OneLine

MAX_ROWS = 500


async def _csv_body(request: Request) -> bytes:
    if request.headers.get("content-type", "").partition(";")[0].strip().lower() != "text/csv":
        raise HTTPException(HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
    return await request.body()


CsvBody = Annotated[bytes, Depends(_csv_body)]


def _reject_formula(text: str) -> str:
    if text.startswith(("=", "+", "-", "@")):
        raise ValueError("must not start with = + - or @, which spreadsheets run as a formula")
    return text


SheetText = Annotated[OneLine, StringConstraints(max_length=200), AfterValidator(_reject_formula)]


@dataclass(frozen=True)
class CsvRow[T]:
    number: int
    """As a spreadsheet shows it: the header is row 1."""
    data: T


class RowError(Schema):
    row: int
    reason: str


class ImportReport(Schema):
    dry_run: bool
    valid_rows: int
    errors: list[RowError]


def import_report(
    rows: Sequence[CsvRow[object]], errors: Iterable[RowError], *, dry_run: bool
) -> ImportReport:
    in_order = sorted(errors, key=lambda error: error.row)
    return ImportReport(dry_run=dry_run, valid_rows=len(rows), errors=in_order)


def read_csv[T: Schema](body: bytes, model: type[T]) -> tuple[list[CsvRow[T]], list[RowError]]:
    header, *lines = _numbered_lines(body)
    columns = _checked_columns(header[1], model)
    if len(lines) > MAX_ROWS:
        raise InvalidInput(f"The file has more than {MAX_ROWS} rows. Split it into parts.")
    rows, errors = [], []
    for number, cells in lines:
        if len(cells) > len(columns):
            errors.append(RowError(row=number, reason="has more cells than the header"))
            continue
        # A blank cell means "not given", so defaults and "Field required" apply to it.
        given = {name: cell for name, cell in zip(columns, cells, strict=False) if cell.strip()}
        try:
            rows.append(CsvRow(number, model.model_validate(given)))
        except ValidationError as error:
            errors.append(RowError(row=number, reason=describe_validation(error.errors())))
    return rows, errors


def drop_duplicates[T, K: Hashable](
    rows: Iterable[CsvRow[T]], keys: Callable[[T], set[K]], saved: Iterable[K]
) -> tuple[list[CsvRow[T]], list[RowError]]:
    """An import never overwrites: a row sharing a key with a saved or earlier one fails."""
    taken = dict.fromkeys(saved, "is already saved")
    unique, errors = [], []
    for row in rows:
        row_keys = keys(row.data)
        if clash := next((taken[key] for key in row_keys if key in taken), None):
            errors.append(RowError(row=row.number, reason=clash))
            continue
        taken |= dict.fromkeys(row_keys, f"repeats row {row.number}")
        unique.append(row)
    return unique, errors


def _numbered_lines(body: bytes) -> list[tuple[int, list[str]]]:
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

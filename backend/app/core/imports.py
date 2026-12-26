"""One set of rules for every import: good rows are kept, and bad ones are explained."""

from collections.abc import Callable, Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Annotated

from pydantic import AfterValidator, Field, StringConstraints, ValidationError

from app.core.errors import InvalidInput, describe_validation
from app.core.schemas import Schema
from app.core.text import OneLine

MAX_ROWS = 500


def _reject_formula(text: str) -> str:
    if text.startswith(("=", "+", "-", "@")):
        raise ValueError("must not start with = + - or @, which spreadsheets run as a formula")
    return text


SheetText = Annotated[OneLine, StringConstraints(max_length=200), AfterValidator(_reject_formula)]


@dataclass(frozen=True)
class SheetRow[T]:
    number: int
    """As a spreadsheet shows it: the header is row 1."""
    data: T


class RowError(Schema):
    row: int
    reason: str


class GivenRow(Schema):
    row: Annotated[int, Field(ge=1, le=10_000_000)]
    values: dict[str, str]
    """By field. A blank value means "not given"."""


class RowsToImport(Schema):
    """Rows that a person has looked at. They are checked again like those of a CSV file."""

    rows: Annotated[list[GivenRow], Field(min_length=1, max_length=MAX_ROWS)]


class ImportReport(Schema):
    dry_run: bool
    valid_rows: int
    errors: list[RowError]


@dataclass(frozen=True)
class CheckedRows[T]:
    valid: Sequence[SheetRow[T]]
    errors: Sequence[RowError]


def check_row_count(count: int) -> None:
    if count > MAX_ROWS:
        raise InvalidInput(f"The file has more than {MAX_ROWS} rows. Split it into parts.")


def check_rows[T: Schema](
    rows: Iterable[tuple[int, Mapping[str, str]]], model: type[T]
) -> CheckedRows[T]:
    valid, errors = [], []
    for number, cells in rows:
        # A blank cell means "not given", so defaults and "Field required" apply to it.
        given = {name: cell for name, cell in cells.items() if cell.strip()}
        try:
            valid.append(SheetRow(number, model.model_validate(given)))
        except ValidationError as error:
            errors.append(RowError(row=number, reason=describe_validation(error.errors())))
    return CheckedRows(valid, errors)


def check_given[T: Schema](sent: RowsToImport, model: type[T]) -> CheckedRows[T]:
    return check_rows(((row.row, row.values) for row in sent.rows), model)


def drop_duplicates[T, K: Hashable](
    rows: Iterable[SheetRow[T]], keys: Callable[[T], set[K]], saved: Iterable[K]
) -> tuple[list[SheetRow[T]], list[RowError]]:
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


def import_report(
    rows: Sequence[SheetRow[object]], errors: Iterable[RowError], *, dry_run: bool
) -> ImportReport:
    in_order = sorted(errors, key=lambda error: error.row)
    return ImportReport(dry_run=dry_run, valid_rows=len(rows), errors=in_order)

"""Which line names the columns, and what each column holds, as far as rules can tell."""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from openpyxl.utils import get_column_letter

from app.core.errors import InvalidInput
from app.core.phone import normalise_phone
from app.files.kinds import field_named
from app.files.schemas import FileKind, MatchedBy, ReadColumn
from app.files.sheet import MAX_COLUMNS, Line

# A title or two may stand above the column names.
_SEARCHED_LINES = 10
# No spreadsheet is wider, and a column beyond this has no letters to name it by.
_WIDEST = 16_384
# One class only: a pattern that has to go back would take minutes on a long hostile cell.
_NUMBER_SIGNS = re.compile(r"[\d ().,+/-]+")


@dataclass(frozen=True)
class Table:
    columns: Sequence[ReadColumn]
    rows: Sequence[Line]
    """Each has one cell for every column."""
    skipped: Sequence[int]
    """Lines above the column names."""
    is_named: bool
    """The first line is certainly made of names, and not somebody's data."""


def read_table(lines: Sequence[Line], kind: FileKind) -> Table:
    at = _header(lines, kind)
    names = lines[at].cells if at is not None else ()
    rows = lines[0 if at is None else at + 1 :]
    if not rows:
        raise InvalidInput("The file has no rows under the column names.")
    # One look at each cell. Width times rows would take minutes when a single line is very wide.
    used = sorted(
        {
            index
            for cells in (names, *(line.cells for line in rows))
            for index, cell in enumerate(cells)
            if cell
        }
    )
    if len(used) > MAX_COLUMNS or max(used, default=0) >= _WIDEST:
        raise InvalidInput(f"The file has more than {MAX_COLUMNS} columns. Remove some of them.")
    shown = [_cell(names, index) or f"Column {get_column_letter(index + 1)}" for index in used]
    rows = [
        Line(line.number, [_cell(line.cells, index) for index in used], line.problem)
        for line in rows
    ]
    columns = _matched(shown, rows, kind)
    return Table(
        columns=columns,
        rows=rows,
        skipped=[line.number for line in lines[:at]] if at else [],
        # A line with text over a column of phone numbers is one of names too.
        is_named=any(
            column.how and _cell(names, index) for index, column in zip(used, columns, strict=True)
        ),
    )


def _cell(cells: Sequence[str], index: int) -> str:
    return cells[index] if index < len(cells) else ""


def _header(lines: Sequence[Line], kind: FileKind) -> int | None:
    """The line with the most known names, or else the first one unless it holds numbers."""
    known = [
        sum(field_named(kind, cell) is not None for cell in line.cells if cell)
        for line in lines[:_SEARCHED_LINES]
    ]
    if most := max(known):
        return known.index(most)
    widths = [sum(bool(cell) for cell in line.cells) for line in lines[:_SEARCHED_LINES]]
    first = next((at for at, width in enumerate(widths) if width > 1), 0)
    has_numbers = any(_is_number(cell) for cell in lines[first].cells)
    return None if has_numbers else first


def _is_number(cell: str) -> bool:
    return bool(_NUMBER_SIGNS.fullmatch(cell)) and any(sign.isdigit() for sign in cell)


def _matched(names: Sequence[str], rows: Sequence[Line], kind: FileKind) -> list[ReadColumn]:
    phones = [_is_phone_column([row.cells[index] for row in rows]) for index in range(len(names))]
    best: dict[str, tuple[bool, int, int]] = {}
    for index, name in enumerate(names):
        if found := field_named(kind, name):
            field, rank = found
            # A serial number may be called "Number" too, so real phone numbers come first.
            order = (field == "phone" and not phones[index], rank, index)
            best[field] = min(best.get(field, order), order)
    matched = {index: (field, MatchedBy.NAME) for field, (_, _, index) in best.items()}
    if kind is FileKind.CONTACTS and "phone" not in best and phones.count(True) == 1:
        matched[phones.index(True)] = ("phone", MatchedBy.CELLS)
    return [
        ReadColumn(name=name, field=field, how=how)
        for index, name in enumerate(names)
        for field, how in [matched.get(index, (None, None))]
    ]


def _is_phone_column(cells: Sequence[str]) -> bool:
    filled = [cell for cell in cells if cell]
    return bool(filled) and all(is_phone(cell) for cell in filled)


def is_phone(text: str) -> bool:
    try:
        normalise_phone(text)
    except ValueError:
        return False
    return True

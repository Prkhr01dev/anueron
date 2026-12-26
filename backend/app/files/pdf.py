"""Finds the one table in a PDF by where its text stands. When it is not clear, it says so."""

import io
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median_low

from pypdf import PageObject, PdfReader

from app.files.sheet import Line, NoTable, Refused, Sheet, check_size

MAX_PAGES = 20
_USE_EXCEL = "Use an Excel or CSV file instead."
_CELL = re.compile(r"\S+(?: \S+)*")
# Letters that the PDF draws but does not name, which is common in Hindi: they come out as control
# characters, as the sign for an unknown one, or as ones private to a font.
_UNREADABLE = re.compile("[\x00-\x1f\ud800-\uf8ff\ufffd]")


@dataclass(frozen=True)
class _Cell:
    text: str
    start: int
    end: int


_Row = tuple[int, list[_Cell]]
_Column = tuple[int, int]


def read_pdf(body: bytes) -> Sheet:
    reader = PdfReader(io.BytesIO(body))
    if reader.is_encrypted:
        raise Refused("The PDF is locked. Save a copy without a password and choose that.")
    if len(reader.pages) > MAX_PAGES:
        raise Refused(f"The PDF has more than {MAX_PAGES} pages. Split it into parts.")
    text = "\n".join(_placed_text(page) for page in reader.pages)
    if not text.strip():
        raise NoTable(f"This PDF is a scan or a photo, so it has no text to read. {_USE_EXCEL}")
    rows = [
        (number, [_Cell(match.group(), *match.span()) for match in _CELL.finditer(line)])
        for number, line in enumerate(filter(str.strip, text.splitlines()), start=1)
    ]
    return _table(rows)


def _placed_text(page: PageObject) -> str:
    placed = page.extract_text(
        extraction_mode="layout",
        layout_mode_space_vertically=False,
    )
    # It leaves out rotated text and text in drawings, and says so only in a log.
    if len("".join(placed.split())) < len("".join(page.extract_text().split())):
        raise NoTable(f"Some of the text in this PDF has no clear place. {_USE_EXCEL}")
    return placed


def _table(rows: Sequence[_Row]) -> Sheet:
    """The table is every line from the first to the last that has the usual number of cells."""
    widths = Counter(len(cells) for _, cells in rows if len(cells) > 1)
    unclear = NoTable(f"The columns of this PDF cannot be told apart reliably. {_USE_EXCEL}")
    if not widths:
        raise unclear
    width = widths.most_common(1)[0][0]
    full = [at for at, (_, cells) in enumerate(rows) if len(cells) == width]
    inside = rows[full[0] : full[-1] + 1]
    columns = _columns([rows[at][1] for at in full])
    header = [cell.text for cell in inside[0][1]]
    lines: list[Line] = []
    for number, cells in inside:
        if lines and [cell.text for cell in cells] == header:
            continue  # Repeated at the top of each page.
        lines.append(_line(number, cells, columns))
        check_size(lines)
    unread = sum(line.problem is not None for line in lines)
    if len(full) < 2 or lines[0].problem or unread * 2 > len(lines):
        raise unclear
    notes = ["Compare the rows with your PDF. PDF files do not mark where a cell ends."]
    if outside := len(rows) - len(inside):
        notes.append(f"Lines of text outside the table were left out: {outside}.")
    return Sheet(lines, notes)


def _columns(rows: Sequence[Sequence[_Cell]]) -> list[_Column]:
    """Where each column usually starts and ends."""
    return [
        (median_low(cell.start for cell in column), median_low(cell.end for cell in column))
        for column in zip(*rows, strict=True)
    ]


def _line(number: int, cells: Sequence[_Cell], columns: Sequence[_Column]) -> Line:
    placed = [""] * len(columns)
    for cell in cells:
        distances = [max(start - cell.end, cell.start - end, 0) for start, end in columns]
        nearest = min(distances)
        at = distances.index(nearest)
        if distances.count(nearest) > 1 or placed[at]:
            return Line(
                number,
                [cell.text for cell in cells],
                "does not fit the columns. A long cell may continue on this line",
            )
        placed[at] = cell.text
    if any(_UNREADABLE.search(text) for text in placed):
        return Line(number, placed, "has letters that this PDF does not name")
    return Line(number, placed)

"""Reads the first filled sheet of an .xlsx file: saved values only, never formulas or links."""

import io
from collections.abc import Iterator
from datetime import datetime, time
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from app.files.sheet import Line, Refused, Sheet, check_size, one_line

MAX_ENTRIES = 500
MAX_UNPACKED_BYTES = 20_000_000
MAX_SHEETS = 20
# Above this a float no longer holds every whole number, so its digits may be wrong.
_EXACT = 2**53


def read_excel(body: bytes) -> Sheet:
    has_merged_cells = _check_archive(body)
    # Read twice, because one reading gives either a formula or its saved result.
    results, formulas = (
        load_workbook(io.BytesIO(body), read_only=True, data_only=is_result, keep_links=False)
        for is_result in (True, False)
    )
    if len(results.worksheets) > MAX_SHEETS:
        raise Refused(f"The file has more than {MAX_SHEETS} sheets. Keep only the one to import.")
    filled = []
    for index, sheet in enumerate(results.worksheets):
        if sheet.sheet_state == "visible" and any(_filled_rows(sheet)):
            filled.append(index)
    if not filled:
        raise Refused("The file is empty.")
    lines: list[Line] = []
    rows = _filled_rows(results.worksheets[filled[0]], formulas.worksheets[filled[0]])
    for line in rows:
        lines.append(line)
        check_size(lines)
    notes = []
    if len(filled) > 1:
        notes.append("The file has several filled sheets. Only the first one was read.")
    if has_merged_cells:
        notes.append(
            "The file has merged cells. Excel keeps their text in the first cell only, "
            "so the others are blank here."
        )
    return Sheet(lines, notes)


def _check_archive(body: bytes) -> bool:
    """An .xlsx file is a zip. Its unpacked size is checked before anything unpacks it."""
    try:
        archive = ZipFile(io.BytesIO(body))
        entries = archive.infolist()
    except (BadZipFile, ValueError, NotImplementedError):
        raise Refused("The file is damaged and cannot be opened.") from None
    names = {entry.filename for entry in entries}
    if "xl/workbook.xml" not in names:
        raise Refused("This is not an Excel (.xlsx), CSV or PDF file.")
    if any(name.lower().endswith("vbaproject.bin") for name in names):
        raise Refused("The file has macros. In Excel, save it as .xlsx and choose it again.")
    if any(
        entry.flag_bits & 1 or entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
        for entry in entries
    ):
        raise Refused("The file is packed in a way we do not read. Save it again in Excel.")
    # `zipfile` never unpacks more of an entry than the size stated here.
    if len(entries) > MAX_ENTRIES or sum(entry.file_size for entry in entries) > MAX_UNPACKED_BYTES:
        raise Refused("The file is too large once it is unpacked. Copy the rows to a new file.")
    sheets = [name for name in names if name.startswith("xl/worksheets/")]
    return any(b"mergeCell " in archive.read(name) for name in sheets)


def _filled_rows(sheet: Worksheet, formulas: Worksheet | None = None) -> Iterator[Line]:
    # What a file says about its own size can be wrong, and would hide rows.
    for each in filter(None, (sheet, formulas)):
        each.reset_dimensions()
    written = formulas.iter_rows() if formulas else iter(())
    for number, row in enumerate(sheet.iter_rows(), start=1):
        source = next(written, ())
        cells = [_text(cell.value) for cell in row]
        while cells and not cells[-1]:
            cells.pop()
        problem = None
        if any(cell.data_type == "e" for cell in row):
            problem = "has an Excel error such as #N/A"
        elif any(
            cell.data_type == "f" and row[at].value is None
            for at, cell in enumerate(source)
            if at < len(row)
        ):
            problem = "has a formula without a saved result. Open the file in Excel and save it"
        if any(cells) or problem:
            yield Line(number, cells, problem)


def _text(value: object) -> str:
    """As the file holds it. Excel keeps a phone number as 9999999999.0, which is not shown."""
    match value:
        case None:
            return ""
        case bool():
            return str(value).upper()
        case float() if value.is_integer() and abs(value) < _EXACT:
            return str(int(value))
        case datetime() if value.time() == time():
            return value.date().isoformat()
        case _:
            return one_line(str(value))

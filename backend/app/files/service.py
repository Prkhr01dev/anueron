"""From an uploaded file to rows a person can check. Nothing here saves anything."""

import asyncio

from app.core.imports import RowError, check_row_count
from app.core.logging import log_event
from app.files.columns import read_table
from app.files.formats import read_sheet
from app.files.schemas import FileKind, FileReading, ReadRow
from app.files.sheet import NoTable
from app.files.suggest import suggest_columns
from app.sarvam.chat import LanguageModels


async def read_file(models: LanguageModels | None, kind: FileKind, body: bytes) -> FileReading:
    try:
        sheet = await read_sheet(body)
    except NoTable as reason:
        return FileReading(
            kind=kind, columns=[], rows=[], errors=[], notes=[], unread_reason=str(reason)
        )
    table = await asyncio.to_thread(read_table, sheet.lines, kind)
    check_row_count(len(table.rows))
    columns = await suggest_columns(models, table, kind) if models else table.columns
    log_event("file.read", kind=kind, rows=len(table.rows), columns=len(columns))
    notes = list(sheet.notes)
    if table.skipped:
        rows = ", ".join(str(number) for number in table.skipped)
        notes.append(f"Text above the column names was left out: row {rows}.")
    return FileReading(
        kind=kind,
        columns=list(columns),
        rows=[
            ReadRow(row=line.number, cells=list(line.cells))
            for line in table.rows
            if not line.problem
        ],
        errors=[
            RowError(row=line.number, reason=line.problem) for line in table.rows if line.problem
        ],
        notes=notes,
        unread_reason=None,
    )

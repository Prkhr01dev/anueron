"""Excel files to download. Text from people is written so Excel never runs it (SECURITY I4)."""

import asyncio
import io
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import Response
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE, Cell
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from pydantic import Field
from sqlalchemy import Select
from sqlalchemy.orm import InstrumentedAttribute

from app.core.schemas import IST, Schema

MAX_EXPORTED = 5_000
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
# For a route that answers with a file.
XLSX_RESPONSE: dict[int | str, dict[str, Any]] = {200: {"content": {XLSX: {}}}}
# Building one keeps a processor busy, and live calls need it too. The others wait in line.
_at_once = asyncio.Semaphore(2)
_FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")
_MAX_CELL = 32_000
_WIDTHS = (12, 60)
_BOLD, _LINK = Font(bold=True), Font(color="2B2BB8", underline="single")


class ChosenRows(Schema):
    """For an export: only these rows, and only if they also match the filters."""

    id: Annotated[list[UUID], Field(max_length=200, default_factory=list)]


def chosen(
    statement: Select[*tuple[Any, ...]], id_column: InstrumentedAttribute[UUID], rows: ChosenRows
) -> Select[*tuple[Any, ...]]:
    return statement.where(id_column.in_(rows.id)) if rows.id else statement


@dataclass(frozen=True)
class Link:
    text: str
    url: str


Value = str | int | float | datetime | Link | None


@dataclass(frozen=True)
class Export:
    """One sheet: a line about the file, the column names, then the rows."""

    name: str
    """Of the file, without the date and ending."""
    about: str
    columns: Sequence[str]
    rows: Sequence[Sequence[Value]]
    is_cut: bool
    """More matched than fit. The first line then says so."""


def words(value: str) -> str:
    """A state such as `ended_early` as people read it."""
    return value.replace("_", " ").capitalize()


async def download(export: Export) -> Response:
    now = datetime.now(IST)
    async with _at_once:
        content = await asyncio.to_thread(_write, export, now)
    headers: Mapping[str, str] = {
        "Content-Disposition": f'attachment; filename="anueron-{export.name}-{now:%Y-%m-%d}.xlsx"',
        "Cache-Control": "no-store",
    }
    return Response(content, media_type=XLSX, headers=headers)


def _write(export: Export, now: datetime) -> bytes:
    book = Workbook()
    sheet = book.active
    about = f"{export.about} Downloaded on {now:%d %b %Y, %H:%M} IST."
    if export.is_cut:
        about += (
            f" NOT COMPLETE: only the newest {MAX_EXPORTED:,} are here. "
            "Use filters to download the rest."
        )
    _put(sheet.cell(1, 1), about)
    for at, name in enumerate(export.columns, start=1):
        _put(sheet.cell(2, at), name)
        sheet.cell(2, at).font = _BOLD
        longest = max((len(_shown(row[at - 1])) for row in export.rows), default=0)
        width = min(max(longest, len(name), _WIDTHS[0]), _WIDTHS[1])
        sheet.column_dimensions[get_column_letter(at)].width = width
    for number, row in enumerate(export.rows, start=3):
        for at, value in enumerate(row, start=1):
            _put(sheet.cell(number, at), value)
    sheet.freeze_panes = "A3"
    file = io.BytesIO()
    book.save(file)
    return file.getvalue()


def _put(cell: Cell, value: Value) -> None:
    match value:
        case Link():
            _put(cell, value.text)
            cell.hyperlink = value.url
            cell.font = _LINK
        case str():
            cell.value = safe_text(value)
            # Otherwise text such as #N/A would become an Excel error.
            cell.data_type = "s"
        case datetime():
            # Excel has no time zones, so the column's name says which one it is.
            cell.value = value.astimezone(IST).replace(tzinfo=None, microsecond=0)
            cell.number_format = "yyyy-mm-dd hh:mm"
        case _:
            cell.value = value


def _shown(value: Value) -> str:
    match value:
        case Link():
            return value.text
        case datetime():
            return "2026-12-25 10:30"
        case _:
            return "" if value is None else str(value)


def safe_text(text: str) -> str:
    """The quote mark keeps it text even after someone copies it into another sheet."""
    text = ILLEGAL_CHARACTERS_RE.sub("", text)
    return (f"'{text}" if text.startswith(_FORMULA_STARTS) else text)[:_MAX_CELL]

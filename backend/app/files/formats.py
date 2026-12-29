"""What kind of file it is, by its content, and reading it safely (SECURITY I1)."""

import asyncio
import sys
from asyncio.subprocess import DEVNULL, PIPE
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.core.config import REPO_ROOT
from app.core.csv_import import read_lines
from app.core.errors import InvalidInput, RateLimited, Unavailable
from app.core.logging import log_event
from app.core.tenancy import business_in_force
from app.files.sheet import Line, NoTable, Sheet, one_line

MAX_FILE_BYTES = 2_000_000
SECONDS = 15
# Old .xls files, and .xlsx files with a password, which Excel wraps in the same container.
_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_at_once = asyncio.Semaphore(2)
WAIT_SECONDS = 20
_reading: set[UUID | None] = set()


class _Answer(BaseModel):
    """What `reader.py` prints: exactly one of these."""

    sheet: Sheet | None = None
    no_table: str | None = None
    refused: str | None = None


async def read_sheet(body: bytes) -> Sheet:
    if body.startswith(_OLE):
        raise InvalidInput(
            "The file has a password or is an old .xls file. "
            "In Excel, save it as .xlsx without a password."
        )
    if body.startswith(b"PK\x03\x04"):
        return await _read_apart("excel", body)
    if b"%PDF-" in body[:1024]:
        return await _read_apart("pdf", body)
    # UTF-16 text holds these too, but starts with a mark. The CSV reader explains that case.
    if b"\0" in body and not body.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise InvalidInput("This is not an Excel (.xlsx), CSV or PDF file.")
    # In a thread, because everybody else would wait while a large one is read.
    return await asyncio.to_thread(_read_text, body)


def _read_text(body: bytes) -> Sheet:
    return Sheet(
        [Line(number, [one_line(cell) for cell in cells]) for number, cells in read_lines(body)]
    )


@asynccontextmanager
async def _turn() -> AsyncIterator[None]:
    """One file at a time for each business, so nobody can take every place."""
    business = business_in_force()
    if business in _reading:
        raise RateLimited("Another file of your business is being read. Try again in a moment.")
    _reading.add(business)
    try:
        try:
            async with asyncio.timeout(WAIT_SECONDS):
                await _at_once.acquire()
        except TimeoutError:
            raise Unavailable("Many files are being read now. Try again in a minute.") from None
        try:
            yield
        finally:
            _at_once.release()
    finally:
        _reading.discard(business)


async def _read_apart(kind: Literal["excel", "pdf"], body: bytes) -> Sheet:
    async with _turn():
        # An empty environment, because ours holds every key.
        reader = await asyncio.create_subprocess_exec(
            *(sys.executable, "-m", "app.files.reader", kind),
            cwd=REPO_ROOT / "backend",
            env={},
            stdin=PIPE,
            stdout=PIPE,
            stderr=DEVNULL,
        )
        try:
            async with asyncio.timeout(SECONDS):
                printed, _ = await reader.communicate(body)
        except TimeoutError:
            log_event("file.timed_out", kind=kind, bytes=len(body))
            raise InvalidInput(
                "The file took too long to read. Copy the rows to a new Excel file."
            ) from None
        finally:
            if reader.returncode is None:
                reader.kill()
                await reader.wait()
    if reader.returncode:
        log_event("file.reader_stopped", kind=kind, code=reader.returncode)
        raise InvalidInput("The file is damaged and cannot be opened.")
    answer = _Answer.model_validate_json(printed)
    if answer.refused:
        raise InvalidInput(answer.refused)
    if answer.no_table or answer.sheet is None:
        raise NoTable(answer.no_table)
    return answer.sheet

"""Runs as a process of its own, one per file: `python -m app.files.reader excel < file`.

A hostile file can keep a library busy for ever or fill the memory, and a thread cannot be
stopped. This process can. It gets no settings, so there is no key in it to steal.
"""

import json
import sys
from collections.abc import Callable
from dataclasses import asdict

from app.files.excel import read_excel
from app.files.pdf import read_pdf
from app.files.sheet import MAX_CELLS, MAX_CHARACTERS, NoTable, Refused, Sheet

MAX_MEMORY_BYTES = 1_000_000_000
_READERS: dict[str, Callable[[bytes], Sheet]] = {"excel": read_excel, "pdf": read_pdf}


def main() -> None:
    if sys.platform == "linux":  # macOS does not allow this limit.
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (MAX_MEMORY_BYTES, MAX_MEMORY_BYTES))
    answer = json.dumps(_read(sys.argv[1], sys.stdin.buffer.read()), ensure_ascii=False)
    # A PDF can hold half of a character, which is not valid text.
    sys.stdout.buffer.write(answer.encode(errors="replace"))


def _read(kind: str, body: bytes) -> dict[str, object]:
    try:
        sheet = _READERS[kind](body)
        if (
            sum(len(line.cells) for line in sheet.lines) > MAX_CELLS
            or sum(len(cell) for line in sheet.lines for cell in line.cells) > MAX_CHARACTERS
        ):
            raise Refused("The file holds too much text. Keep only the columns to import.")
        return {"sheet": asdict(sheet)}
    except Refused as refusal:
        return {"refused": str(refusal)}
    except NoTable as reason:
        return {"no_table": str(reason)}
    except (Exception, MemoryError):  # noqa: BLE001 - what a library does with a broken file
        return {"refused": "The file is damaged and cannot be opened."}


if __name__ == "__main__":
    main()

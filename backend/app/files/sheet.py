"""What the readers of every file type return, and their shared limits.

The readers run in a process of their own, so nothing here may import the rest of the app.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field

# Titles above the column names are not counted as rows by anyone but us.
MAX_LINES = 500 + 20
MAX_COLUMNS = 50
MAX_CHARACTERS = 1_000_000
# Blank cells count too: one filled cell at the far right brings 16,383 of them.
MAX_CELLS = 1_000_000


class Refused(Exception):
    """The file is not one we read. The reason is shown to the owner and never quotes the file."""


class NoTable(Exception):
    """The file is fine, but guessing its rows could give wrong ones. The reason is shown too."""


@dataclass(frozen=True)
class Line:
    number: int
    """As a spreadsheet shows it. In a PDF, the line of text counted from the top."""
    cells: Sequence[str]
    problem: str | None = None
    """Why this line cannot be used at all."""


@dataclass(frozen=True)
class Sheet:
    lines: Sequence[Line]
    """Only lines that hold something."""
    notes: Sequence[str] = field(default_factory=list)


def one_line(text: str) -> str:
    return " ".join(text.split())


def check_size(lines: Sequence[Line]) -> None:
    """Called while reading, so that a huge file is given up early."""
    if len(lines) > MAX_LINES:
        raise Refused("The file has more than 500 rows. Split it into parts.")

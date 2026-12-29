from time import perf_counter

import pytest

from app.core.errors import InvalidInput
from app.files.columns import read_table
from app.files.schemas import FileKind
from app.files.sheet import Line


def test_a_hostile_first_line_is_read_at_once() -> None:
    """The whole server waits while a header is read, so its cost must grow with its length only."""
    hostile = "1" * 131_000 + "x"
    started = perf_counter()
    read_table([Line(1, [hostile] * 15), Line(2, ["a"] * 15)], FileKind.CONTACTS)
    assert perf_counter() - started < 1


@pytest.mark.parametrize(
    ("first", "is_data"),
    [("98765 43210", True), ("+91-98765.4", True), ("Aug 2026", False), ("+/-", False)],
)
def test_a_first_line_with_a_number_is_data(first: str, is_data: bool) -> None:
    table = read_table([Line(1, ["Asha", first]), Line(2, ["Ravi", "1"])], FileKind.PRODUCTS)
    assert len(table.rows) == (2 if is_data else 1)


class _Counted(list[str]):
    """Counts how often somebody asks for its length, as a look at a single cell does."""

    asked = 0

    def __len__(self) -> int:
        self.asked += 1
        return super().__len__()


def test_one_wide_line_does_not_make_the_others_wide() -> None:
    short = [_Counted(["Asha", "9999999999"]) for _ in range(3)]
    wide = ["Ravi", "8888888888", *[""] * 16_000]
    lines = [Line(at, cells) for at, cells in enumerate([["Name", "Mobile"], *short, wide], 1)]
    table = read_table(lines, FileKind.CONTACTS)
    assert [column.name for column in table.columns] == ["Name", "Mobile"]
    assert len(table.rows) == 4
    assert max(cells.asked for cells in short) < 100


def test_a_column_no_spreadsheet_can_have_is_refused() -> None:
    far = [Line(1, ["Name", "Mobile"]), Line(2, ["Asha", *[""] * 20_000, "x"])]
    with pytest.raises(InvalidInput, match="more than 50 columns"):
        read_table(far, FileKind.CONTACTS)
    last_in_excel = [Line(1, ["Name", "Mobile"]), Line(2, ["Asha", *[""] * 16_382, "x"])]
    assert read_table(last_in_excel, FileKind.CONTACTS).columns[-1].name == "Column XFD"

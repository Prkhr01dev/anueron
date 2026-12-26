from time import perf_counter

import pytest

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

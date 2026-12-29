import tracemalloc

import pytest

from app.core.csv_import import read_lines
from app.core.errors import InvalidInput


def test_blank_lines_are_not_kept_in_memory() -> None:
    body = b"name\n" + b"\n" * 100_000 + b"Asha\n"
    tracemalloc.start()
    try:
        assert read_lines(body) == [(1, ["name"]), (100_002, ["Asha"])]
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak < 20 * len(body)


def test_a_file_with_far_too_many_rows_is_given_up_early() -> None:
    assert len(read_lines(b"Asha\n" * 520)) == 520
    never_reached = b'"open'
    with pytest.raises(InvalidInput, match="more than 500 rows"):
        read_lines(b"Asha\n" * 521 + never_reached)

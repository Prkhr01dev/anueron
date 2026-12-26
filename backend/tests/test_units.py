import pytest

from app.core.units import names_no_thing, same_unit, unit_in


@pytest.mark.parametrize("said", ["पीसेस", "और पीस", "ऐसे ही", "Pieces", "मीटर"])
def test_a_word_that_only_counts_names_no_thing(said: str) -> None:
    assert names_no_thing(said)


@pytest.mark.parametrize("said", ["साड़ी", "पीस साड़ी", "soap bar", "bag", "डिब्बा", "और साड़ी"])
def test_a_thing_keeps_its_name(said: str) -> None:
    assert not names_no_thing(said)


def test_spoken_forms_of_one_unit_are_the_same() -> None:
    assert same_unit("पीसेस", "piece")
    assert same_unit("मीटर", "metre")
    assert not same_unit("packet", "piece")
    assert (unit_in("और पीसेस"), unit_in("ऐसे ही")) == ("पीसेस", None)

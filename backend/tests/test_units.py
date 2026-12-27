import pytest

from app.core.units import names_no_thing, same_unit, unit_in, units_in_one


@pytest.mark.parametrize("said", ["पीसेस", "और पीस", "ऐसे ही", "Pieces", "मीटर"])
def test_a_word_that_only_counts_names_no_thing(said: str) -> None:
    assert names_no_thing(said)


@pytest.mark.parametrize("said", ["साड़ी", "पीस साड़ी", "soap bar", "bag", "डिब्बा", "और साड़ी"])
def test_a_thing_keeps_its_name(said: str) -> None:
    assert not names_no_thing(said)


@pytest.mark.parametrize(
    ("said", "catalogue"),
    [
        ("थान", "than"),
        ("जोड़ी", "pair"),
        ("ग्राम", "gram"),
        ("सेट", "set"),
        ("रोल", "roll"),
        ("बंडल", "bundle"),
        ("गज", "yard"),
        ("बोरी", "sack"),
        ("डज़न", "dozen"),
        ("केजी", "kg"),
    ],
)
def test_a_unit_is_known_in_both_languages(said: str, catalogue: str) -> None:
    assert units_in_one(said, catalogue) == 1


def test_only_what_is_always_true_is_converted() -> None:
    assert units_in_one("दर्जन", "piece") == 12
    assert units_in_one("किलो", "gram") == 1000
    assert units_in_one("litre", "ml") == 1000


@pytest.mark.parametrize(
    ("said", "catalogue"),
    [
        ("packet", "piece"),
        ("थान", "metre"),
        ("roll", "metre"),
        ("bundle", "piece"),
        ("set", "piece"),
        ("जोड़ी", "piece"),
        ("गज", "metre"),
        ("gram", "kg"),
        ("piece", "dozen"),
        ("dozen", "packet"),
        ("carton", "box"),
        ("quintal", "kg"),
        ("something", "piece"),
    ],
)
def test_different_units_are_never_taken_for_one(said: str, catalogue: str) -> None:
    assert units_in_one(said, catalogue) is None


def test_spoken_forms_of_one_unit_are_the_same() -> None:
    assert same_unit("पीसेस", "piece")
    assert same_unit("मीटर", "metre")
    assert not same_unit("packet", "piece")
    assert (unit_in("और पीसेस"), unit_in("ऐसे ही")) == ("पीसेस", None)

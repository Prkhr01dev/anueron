import pytest

from app.core.text import comparable


@pytest.mark.parametrize(
    ("one", "other"),
    [("सर्फ़", "सर्फ"), ("फ़ोन", "फोन"), ("Surf  1-KG", "surf 1 kg")],
)
def test_spellings_that_sound_the_same_compare_as_equal(one: str, other: str) -> None:
    assert comparable(one) == comparable(other)


def test_vowel_signs_still_tell_words_apart() -> None:
    assert comparable("कम") != comparable("काम")

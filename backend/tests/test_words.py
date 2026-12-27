import pytest

from app.core.text import comparable
from app.core.words import sounds_like, word_forms


@pytest.mark.parametrize(
    ("one", "several"),
    [
        ("sheet", "sheets"),
        ("battery", "batteries"),
        ("box", "boxes"),
        ("brush", "brushes"),
        ("case", "cases"),
        ("glass", "glasses"),
        ("potato", "potatoes"),
        ("chunri", "chunris"),
        ("चूड़ी", "चूड़ियाँ"),
        ("चूड़ी", "चूड़ियां"),
        ("चूड़ी", "चूड़ियों"),
        ("बोतल", "बोतलें"),
        ("बोतल", "बोतलों"),
        ("कुर्ता", "कुर्ते"),
        ("कुर्ता", "कुर्तों"),
        ("तौलिया", "तौलिए"),
        ("माला", "मालाएँ"),
    ],
)
def test_one_and_several_are_the_same_word(one: str, several: str) -> None:
    assert word_forms(comparable(one)) & word_forms(comparable(several))


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("belts", "bedsheet"),
        ("bus", "bu"),
        ("ac", "acs"),
        ("माल", "माला"),
        ("दाल", "दाना"),
        ("glass", "glas"),
        ("2l", "2ls"),
    ],
)
def test_other_words_stay_apart(one: str, other: str) -> None:
    assert not word_forms(comparable(one)) & word_forms(comparable(other))


@pytest.mark.parametrize(
    ("hindi", "english"),
    [
        ("कॉटन", "cotton"),
        ("साड़ी", "saree"),
        ("साड़ियाँ", "saree"),
        ("बेडशीट", "bedsheet"),
        ("चादर", "chadar"),
        ("कंबल", "kambal"),
        ("शैंपू", "shampoo"),
        ("टिफ़िन", "tiffins"),
        ("दुपट्टे", "dupatta"),
        ("पैकेट", "packet"),
        # Alike, and still another thing: so a sound alone never decides.
        ("पेपर", "pepper"),
    ],
)
def test_a_word_can_be_heard_in_both_scripts(hindi: str, english: str) -> None:
    assert sounds_like(hindi, english)
    assert sounds_like(english, hindi)


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("belts", "bedsheet"),
        ("बेल्ट्स", "bedsheet"),
        ("एसी", "saree"),
        ("एसी", "AC"),
        ("तौलिए", "bedsheet"),
        ("तौलिए", "saree"),
        ("१०", "10kg"),
    ],
)
def test_other_things_do_not_sound_alike(one: str, other: str) -> None:
    assert not sounds_like(one, other)

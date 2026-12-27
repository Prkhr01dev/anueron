"""When two words are the same word: one thing or several, and Hindi or Latin letters."""

import re
import unicodedata

from app.core.text import comparable

# After `comparable`, so without the dot below a letter. Longest endings first.
_HINDI_PLURALS = (
    ("ियाँ", ("ी", "िया")),
    ("ियां", ("ी", "िया")),
    ("ियों", ("ी", "िया")),
    ("ाएँ", ("ा",)),
    ("ाएं", ("ा",)),
    ("िए", ("िया",)),
    ("ें", ("",)),
    ("ों", ("", "ा")),
    ("े", ("ा",)),
)
_LONGER_IN_PLURAL = ("xes", "ches", "shes", "sses", "zzes", "oes")
# "glass" and "bus" name one thing. "Saris" are several, so "is" is not here.
_NO_PLURAL = ("ss", "us")
_SHORTEST_PLURAL = 4


def word_forms(word: str) -> frozenset[str]:
    """The word, and what it can be the plural of. Two words are the same if these meet."""
    if word.isascii():
        return frozenset({word, _english_singular(word)})
    for ending, singulars in _HINDI_PLURALS:
        # Two letters must be left, or a short word loses all that tells it from others.
        if word.endswith(ending) and len(word) - len(ending) > 1:
            stem = word.removesuffix(ending)
            return frozenset({word, *(stem + singular for singular in singulars)})
    return frozenset({word})


def _english_singular(word: str) -> str:
    if not word.isalpha() or len(word) < _SHORTEST_PLURAL or word.endswith(_NO_PLURAL):
        return word
    if word.endswith("ies") and len(word) > _SHORTEST_PLURAL:
        return word.removesuffix("ies") + "y"
    if word.endswith(_LONGER_IN_PLURAL):
        return word.removesuffix("es")
    return word.removesuffix("s")


_LATIN = (
    (r"sh", "S"),
    (r"chh?", "C"),
    (r"ph", "f"),
    (r"([kgtdbj])h", r"\1"),
    (r"ck|q", "k"),
    (r"x", "ks"),
    (r"c(?=[eiy])", "s"),
    (r"c", "k"),
    (r"z", "j"),
    (r"w", "v"),
    (r"(?<!^)[hy]", ""),
    (r"[aeiou]", ""),
)
_HINDI = str.maketrans(
    dict(
        zip(
            "कखगघचछजझटठतथडढदधनणङञपफबभमरलळवशषसहयऋृं",
            "kkggCCjjttttddddnnnnpfbbmrllvSSshyrrn",
            strict=True,
        )
    )
)
_FEWEST_SOUNDS = 2


def sounds_like(one: str, other: str) -> bool:
    """Whether two words, in any script, have the same consonants in the same order.

    Never enough on its own: "paper" and "pepper" sound alike to it.
    """
    ours, theirs = _sounds(one), _sounds(other)
    if len(ours) >= _FEWEST_SOUNDS and ours == theirs:
        return True
    return bool(word_forms(comparable(one)) & word_forms(comparable(other)))


def _sounds(word: str) -> str:
    """Empty for a word with other signs in it, such as a size."""
    plain = unicodedata.normalize("NFKC", word).casefold()
    if plain.isascii():
        if not plain.isalpha():
            return ""
        heard = _english_singular(plain)
        for letters, sound in _LATIN:
            heard = re.sub(letters, sound, heard)
    else:
        # The dot below makes another sound of these: "ड़" is heard as an r.
        dotted = plain.replace("ड़", "र").replace("ढ़", "र")
        [*_, singular] = sorted(word_forms(comparable(dotted)), key=len, reverse=True)
        heard = "".join(
            char if char.isascii() and char.isalpha() else "" for char in singular.translate(_HINDI)
        )
        heard = heard[:1] + re.sub(r"[hy]", "", heard[1:])
    return re.sub(r"(.)\1+", r"\1", re.sub(r"[mn](?=[pb])", "n", heard))

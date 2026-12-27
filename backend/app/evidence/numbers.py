"""Numbers as people say them: digits and words, in Hindi, Hinglish and English.

Ordinary words that only look like numbers are left out. A number we fail to hear goes to a
person, but one we imagine could let a wrong value through.
"""

import re
import unicodedata
from collections.abc import Iterator

from app.core.text import JOINERS

_UNITS = """
0 शून्य ज़ीरो जीरो zero shunya
1 एक वन one ek
2 दो टू two do
3 तीन थ्री three teen
4 चार फोर four char chaar
5 पाँच पांच पाच फाइव five paanch panch
6 छह छः छ छे छै सिक्स six chhe chhah cheh
7 सात सेवन seven saat
8 आठ एट eight aath
9 नौ नाइन nine nau
10 दस टेन ten das
11 ग्यारह इलेवन eleven gyarah gyaarah
12 बारह ट्वेल्व twelve barah baarah
13 तेरह thirteen terah
14 चौदह fourteen chaudah
15 पंद्रह पन्द्रह पंदरह fifteen pandrah
16 सोलह sixteen solah
17 सत्रह सतरह seventeen satrah
18 अठारह अट्ठारह eighteen atharah athara
19 उन्नीस nineteen unnis
20 बीस ट्वेंटी twenty bees bis
21 इक्कीस ikkis
22 बाईस बाइस bais baees
23 तेईस तेइस teis
24 चौबीस chaubis
25 पच्चीस पचीस pachchis pachis
26 छब्बीस chhabbis
27 सत्ताईस सत्ताइस sattais
28 अट्ठाईस अट्ठाइस अठाईस atthais
29 उनतीस उन्तीस untis
30 तीस थर्टी thirty tees
31 इकतीस इकत्तीस
32 बत्तीस battis
33 तैंतीस तेतीस
34 चौंतीस चौतीस
35 पैंतीस paintis
36 छत्तीस chhattis
37 सैंतीस
38 अड़तीस
39 उनतालीस उन्तालीस
40 चालीस फोर्टी forty chalis chaalis
41 इकतालीस
42 बयालीस
43 तैंतालीस
44 चौवालीस चवालीस
45 पैंतालीस paintalis
46 छियालीस
47 सैंतालीस
48 अड़तालीस
49 उनचास उनंचास
50 पचास फिफ्टी fifty pachas pachaas
51 इक्यावन
52 बावन
53 तिरपन तिरेपन
54 चौवन
55 पचपन
56 छप्पन
57 सत्तावन
58 अट्ठावन अठावन
59 उनसठ
60 साठ sixty
61 इकसठ
62 बासठ
63 तिरसठ तिरेसठ
64 चौंसठ चौसठ
65 पैंसठ
66 छियासठ
67 सड़सठ
68 अड़सठ
69 उनहत्तर
70 सत्तर seventy sattar
71 इकहत्तर
72 बहत्तर
73 तिहत्तर
74 चौहत्तर
75 पचहत्तर pachhattar
76 छिहत्तर
77 सतहत्तर
78 अठहत्तर
79 उनासी उन्यासी
80 अस्सी eighty assi
81 इक्यासी
82 बयासी
83 तिरासी
84 चौरासी
85 पचासी
86 छियासी
87 सत्तासी
88 अट्ठासी अठासी
89 नवासी
90 नब्बे ninety nabbe
91 इक्यानवे इक्यानबे
92 बानवे बानबे
93 तिरानवे
94 चौरानवे
95 पचानवे पंचानवे
96 छियानवे
97 सत्तानवे
98 अट्ठानवे अठानवे
99 निन्यानवे निन्यानबे
1.5 डेढ़ dedh
2.5 ढाई dhai
0.5 आधा आधी half aadha
"""
_SCALES = """
12 दर्जन डज़न dozen dozens darjan
100 सौ हंड्रेड hundred sau
1000 हज़ार हजार थाउज़ेंड thousand hazar hazaar
100000 लाख lakh lac
"""
_ADDED = """
0.5 साढ़े saadhe sadhe
0.25 सवा sava
-0.25 पौने paune
"""
_PARTS = """
0.5 आधा आधी half aadha
0.25 quarter
"""
MARKS = "\u0900-\u0963\u0970-\u097f" + JOINERS
_TOKEN = re.compile(rf"\d+(?:,\d{{2,3}})*(?:\.\d+)?|(?:[^\W\d_]|[{MARKS}])+|[^\s]")
_NUMBER = re.compile(r"\d+(?:,\d{2,3})*(?:\.\d+)?")
_FRACTIONS = {"½": 0.5, "¼": 0.25, "¾": 0.75}
_WITH_FRACTION = re.compile(r"(?:(?<![\d.,])(\d{1,6})\s*)?([½¼¾])")


def plain_word(word: str) -> str:
    """One spelling for the marks that people and transcripts use differently."""
    text = unicodedata.normalize("NFKC", word).casefold()
    return re.sub(rf"[\u093c{JOINERS}]", "", text).replace("\u0901", "\u0902")


def word_values(lines: str) -> dict[str, float]:
    """Reads a table with a value and then its words on each line."""
    rows = (line.split() for line in lines.split("\n") if line)
    return {plain_word(word): float(value) for value, *words in rows for word in words}


def words_of(text: str) -> list[str]:
    """Numbers, words and punctuation marks, one by one."""
    text = _WITH_FRACTION.sub(_as_decimal, text)
    # A mark or joiner that belongs to no letter leaves nothing behind.
    return [word for token in _TOKEN.findall(text) if (word := plain_word(token))]


def _as_decimal(found: re.Match[str]) -> str:
    whole, fraction = found.groups()
    return f" {float(whole or 0) + _FRACTIONS[fraction]} "


def word_set(text: str) -> frozenset[str]:
    return frozenset(words_of(text))


UNIT_WORDS, _SCALE_WORDS, _ADDED_WORDS, _PART_WORDS = map(
    word_values, (_UNITS, _SCALES, _ADDED, _PARTS)
)
_AND = word_set("and और aur")
_ONE = word_set("a an एक ek")
_POINT = word_set("point पॉइंट पॉइन्ट प्वाइंट दशमलव")
ENGLISH_TENS = word_set("twenty thirty forty fifty sixty seventy eighty ninety")
# "भेज दो" asks to send. It does not say two.
_BEFORE_GIVE = word_set(
    "भेज दे कर लिख लिखवा लगा बता डाल रख भिजवा मंगवा करवा छोड़ हटा रहने जाने पहुंचा "
    "bhej de kar likh likhwa laga bata daal rakh bhijwa mangwa karwa chhod hata rehne"
)
_ENGLISH_DO = word_set("i you we they not it that what so can to don t")


_IN_WORDS = {
    int(value): word
    for value, word, *_ in (line.split() for line in _UNITS.split("\n") if line)
    if value.isdecimal()
}


def in_words(number: int) -> str:
    """The Hindi words for a whole number below one crore: 1250 is "एक हज़ार दो सौ पचास"."""
    if not 0 <= number < 10_000_000:
        raise ValueError("only whole numbers below one crore have words here")
    words = []
    rest = number
    for size, name in ((100_000, "लाख"), (1000, "हज़ार"), (100, "सौ")):
        count, rest = divmod(rest, size)
        if count:
            words.append(f"{_IN_WORDS[count]} {name}")
    if rest or not words:
        words.append(_IN_WORDS[rest])
    return " ".join(words)


def numbers_in(text: str) -> set[float]:
    """Every number that was said as a whole: "एक सौ बीस" is 120, and not also 100 or 20."""
    return set(_numbers(words_of(text)))


class _Number:
    """A number being read, one word at a time."""

    def __init__(self) -> None:
        self.total, self.current, self.added = 0.0, 0.0, 0.0
        self.room = 0.0  # what may still be added: under 100 after "hundred"
        self.begun = False

    def takes(self, value: float) -> bool:
        return not self.begun or value < self.room

    def add(self, value: float, room: float) -> None:
        self.current += value + self.added
        self.added, self.room, self.begun = 0, room, True

    def add_part(self, part: float) -> None:
        self.current += part
        self.room = 0

    def multiply(self, scale: float) -> None:
        self.current = (self.current or 1) + self.added
        self.added, self.begun = 0, True
        if scale == 100:
            self.current, self.room = self.current * scale, scale
        else:
            self.total += self.current * scale
            self.current, self.room = 0, scale if scale > 100 else 0


def _numbers(words: list[str]) -> Iterator[float]:
    number = _Number()
    read = 0
    for index, word in enumerate(words):
        if index < read:
            continue
        if number.begun and (part := _part(words, index)):
            size, read = part
            number.add_part(size)
            continue
        value = _value(words, index)
        if value is None and word in _SCALE_WORDS:
            number.multiply(_SCALE_WORDS[word])
            continue
        if word == "and" and number.room >= 100:
            continue
        if number.begun and (value is None or not number.takes(value)):
            yield number.total + number.current
            number = _Number()
        if value is not None:
            number.add(value, room=10 if word in ENGLISH_TENS else 0)
        else:
            number.added = _ADDED_WORDS.get(word, 0)
    if number.begun:
        yield number.total + number.current


def _part(words: list[str], index: int) -> tuple[float, int] | None:
    """The rest of "two and a half" or "two point five", and where it ends.

    Read as two numbers, the 2 would pass for what was said.
    """
    word, *after = words[index : index + 3]
    if word in _POINT and after and 0 <= (digit := UNIT_WORDS.get(after[0], -1)) < 10:
        return digit / 10, index + 2
    if word in _POINT and after and re.fullmatch(r"\d", after[0]):
        return int(after[0]) / 10, index + 2
    if word in _AND:
        skipped = 1 if after and after[0] in _ONE else 0
        if len(after) > skipped and (size := _PART_WORDS.get(after[skipped])):
            return size, index + skipped + 2
    return None


def _value(words: list[str], index: int) -> float | None:
    word = words[index]
    if _NUMBER.fullmatch(word):
        return float(word.replace(",", ""))
    before = words[index - 1] if index else ""
    after = words[index + 1] if index + 1 < len(words) else ""
    if word in ("दो", "do") and (before in _BEFORE_GIVE or {before, after} & _ENGLISH_DO):
        return None
    return UNIT_WORDS.get(word)

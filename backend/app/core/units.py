"""Words for how things are counted. They are never the name of a thing."""

from app.core.text import comparable

DOZEN = 12


def _groups(*lines: str) -> tuple[frozenset[str], ...]:
    """Only words for the same unit share a line. A carton is not a box."""
    return tuple(frozenset(comparable(word) for word in line.split()) for line in lines)


_ONLY_UNITS = _groups(
    "packet packets pack packs pkt pkts पैकेट पैकेट्स पैकेटों पैकट पैकिट",
    "piece pieces pc pcs पीस पीसेस पीसेज पीसेज़ पीसों नग",
    "kg kgs kilo kilos kilogram kilograms किलो किलोग्राम केजी",
    "gram grams gm gms ग्राम",
    "litre litres liter liters ltr लीटर लिटर",
    "ml millilitre millilitres milliliter milliliters एमएल मिलीलीटर",
    "metre metres meter meters mtr mtrs मीटर मीटर्स",
    "yard yards gaj गज",
    "foot feet ft फुट फीट",
    "than thaan थान",
    "pair pairs jodi jodis joda जोड़ी जोड़ियाँ जोड़ा जोड़े पेयर",
    "quintal quintals क्विंटल कुंतल",
    "dozen dozens darjan दर्जन डज़न",
)
# These can also be what somebody wants to buy, so alone they may well name a thing.
_UNITS_OR_THINGS = _groups(
    "bar bars बार टिकिया tikiya",
    "bottle bottles बोतल बोतलें बॉटल botal",
    "box boxes बॉक्स डिब्बा डिब्बे dibba",
    "carton cartons कार्टन पेटी peti",
    "bag bags बैग बैग्स",
    "pouch pouches पाउच",
    "roll rolls रोल रोल्स",
    "bundle bundles बंडल बंडल्स",
    "bale bales गाँठ गांठ",
    "set sets सेट सेट्स",
    "sack sacks bori बोरी बोरियाँ बोरा बोरे",
    "tin tins टिन",
    "can cans कैन",
    "jar jars जार",
    "tube tubes ट्यूब",
    "tray trays ट्रे",
    "crate crates क्रेट",
    "sheet sheets शीट",
    "strip strips स्ट्रिप",
)
# True for every product. How many metres a bolt has, or pieces a set, is for a person to say.
_HOLDS = (("dozen", "piece", DOZEN), ("kg", "gram", 1000), ("litre", "ml", 1000))
NOT_PIECES = " ".join(
    word for unit in _ONLY_UNITS + _UNITS_OR_THINGS if "piece" not in unit for word in sorted(unit)
)
"""Every word that counts in something else than single pieces."""
[_FILLERS] = _groups("और ऐसे ही aur aise hi more other")


def same_unit(one: str, other: str) -> bool:
    pair = {comparable(one), comparable(other)}
    return len(pair) == 1 or any(pair <= words for words in _ONLY_UNITS + _UNITS_OR_THINGS)


def units_in_one(said: str, wanted: str) -> int | None:
    """How many of the unit wanted make one of the unit said. None when it is not certain."""
    if same_unit(said, wanted):
        return 1
    return next(
        (
            count
            for large, small, count in _HOLDS
            if same_unit(said, large) and same_unit(wanted, small)
        ),
        None,
    )


def is_piece(unit: str | None) -> bool:
    return unit is not None and same_unit(unit, "piece")


def is_dozen(unit: str | None) -> bool:
    return unit is not None and same_unit(unit, "dozen")


def names_no_thing(said: str) -> bool:
    """True of words such as "पीसेस", "और पीस" or "ऐसे ही", which say how many but not of what."""
    words = [comparable(word) for word in said.split()]
    return all(word in _FILLERS or any(word in unit for unit in _ONLY_UNITS) for word in words)


def unit_in(said: str) -> str | None:
    return next(
        (word for word in said.split() if any(comparable(word) in unit for unit in _ONLY_UNITS)),
        None,
    )

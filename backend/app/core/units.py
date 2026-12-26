"""Words for how things are counted. They are never the name of a thing."""

from app.core.text import comparable


def _groups(*lines: str) -> tuple[frozenset[str], ...]:
    """Only words for the same unit share a line. A carton is not a box."""
    return tuple(frozenset(comparable(word) for word in line.split()) for line in lines)


_ONLY_UNITS = _groups(
    "packet packets pack packs pkt पैकेट पैकेट्स पैकेटों पैकट",
    "piece pieces pc pcs पीस पीसेस पीसेज पीसेज़ पीसों नग",
    "kg kgs kilo kilos kilogram किलो किलोग्राम",
    "litre litres liter liters लीटर",
    "metre metres meter meters मीटर",
    "dozen dozens दर्जन darjan",
)
# These can also be what somebody wants to buy, so alone they may well name a thing.
_UNITS_OR_THINGS = _groups(
    "bar bars बार टिकिया tikiya",
    "bottle bottles बोतल बोतलें बॉटल botal",
    "box boxes बॉक्स डिब्बा डिब्बे dibba",
    "carton cartons कार्टन पेटी peti",
    "bag bags बैग बैग्स",
    "pouch pouches पाउच",
)
[_FILLERS] = _groups("और ऐसे ही aur aise hi more other")


def same_unit(one: str, other: str) -> bool:
    pair = {comparable(one), comparable(other)}
    return len(pair) == 1 or any(pair <= words for words in _ONLY_UNITS + _UNITS_OR_THINGS)


def names_no_thing(said: str) -> bool:
    """True of words such as "पीसेस", "और पीस" or "ऐसे ही", which say how many but not of what."""
    words = [comparable(word) for word in said.split()]
    return all(word in _FILLERS or any(word in unit for unit in _ONLY_UNITS) for word in words)


def unit_in(said: str) -> str | None:
    return next(
        (word for word in said.split() if any(comparable(word) in unit for unit in _ONLY_UNITS)),
        None,
    )

"""Finding the product a contact named. Never a guess: more than one match is no match."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.commerce.catalogue import find_products
from app.core.text import comparable
from app.evidence.extraction import ItemMatch
from app.evidence.models import ReviewReason

# Only words for the same thing. A carton is not a box, and a dozen is not a packet.
_SAME_UNIT = tuple(
    frozenset(comparable(word) for word in words.split())
    for words in (
        "packet packets pack packs pkt पैकेट पैकेट्स पैकेटों पैकट",
        "piece pieces pc pcs पीस नग",
        "bar bars बार टिकिया tikiya",
        "bottle bottles बोतल बोतलें बॉटल botal",
        "box boxes बॉक्स डिब्बा डिब्बे dibba",
        "carton cartons कार्टन पेटी peti",
        "bag bags बैग बैग्स",
        "pouch pouches पाउच",
        "kg kgs kilo kilos kilogram किलो किलोग्राम",
        "litre litres liter liters लीटर",
    )
)


async def match_product(session: AsyncSession, name: str, unit: str | None) -> ItemMatch:
    found = await find_products(session, name)
    if not found:
        return ItemMatch(problem=ReviewReason.NO_MATCH)
    if len(found) > 1:
        return ItemMatch(problem=ReviewReason.SEVERAL_MATCHES)
    [product] = found
    clear = unit is not None and _same_unit(unit, product.unit)
    return ItemMatch(product.id, product.name, None if clear else ReviewReason.UNIT_UNCLEAR)


def _same_unit(said: str, sold: str) -> bool:
    pair = {comparable(said), comparable(sold)}
    return len(pair) == 1 or any(pair <= words for words in _SAME_UNIT)

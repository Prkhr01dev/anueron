"""Finding the product a contact named. Never a guess: more than one match is no match."""

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.commerce import repository
from app.commerce.catalogue import find_products, sounding_like
from app.commerce.models import Product
from app.core.units import is_piece, units_in_one
from app.evidence.extraction import Heard, ItemMatch
from app.evidence.models import ReviewReason

# More would crowd out the call itself. Without the list, only the name decides.
_MOST_NAMES = 200


async def product_names(session: AsyncSession) -> list[str]:
    products = await repository.catalogue(session)
    return [product.name for product in products] if len(products) <= _MOST_NAMES else []


async def match_product(session: AsyncSession, heard: Heard) -> ItemMatch:
    found = await _found(session, heard)
    if not found:
        return ItemMatch(problem=ReviewReason.NO_MATCH)
    if len(found) > 1:
        return ItemMatch(problem=ReviewReason.SEVERAL_MATCHES)
    [product] = found
    factor = units_in_one(heard.unit, product.unit) if heard.unit else 1
    # "Ten shirts" are ten pieces. Of soap sold by the packet, "ten" may mean bars or packets.
    # The check of the words then looks for another unit that the model left out.
    clear = factor if heard.unit else is_piece(product.unit)
    problem = None if clear else ReviewReason.UNIT_UNCLEAR
    return ItemMatch(product.id, product.name, factor, problem)


async def _found(session: AsyncSession, heard: Heard) -> Sequence[Product]:
    """By name. Else what the model chose, if that is in the list and sounds like what was said.

    Each alone would be a guess. The model turns belts into bedsheets, and a sound turns paper
    into pepper.
    """
    if (found := await find_products(session, heard.name)) or not heard.chosen:
        return found
    alike = await sounding_like(session, heard.name)
    return alike if any(product.name == heard.chosen for product in alike) else []

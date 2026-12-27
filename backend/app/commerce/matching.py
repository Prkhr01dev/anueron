"""Finding the product a contact named. Never a guess: more than one match is no match."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.commerce.catalogue import find_products
from app.core.units import units_in_one
from app.evidence.extraction import ItemMatch
from app.evidence.models import ReviewReason


async def match_product(session: AsyncSession, name: str, unit: str | None) -> ItemMatch:
    found = await find_products(session, name)
    if not found:
        return ItemMatch(problem=ReviewReason.NO_MATCH)
    if len(found) > 1:
        return ItemMatch(problem=ReviewReason.SEVERAL_MATCHES)
    [product] = found
    factor = units_in_one(unit, product.unit) if unit else 1
    clear = unit and factor
    problem = None if clear else ReviewReason.UNIT_UNCLEAR
    return ItemMatch(product.id, product.name, factor, problem)

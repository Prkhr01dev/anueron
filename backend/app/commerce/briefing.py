"""What the voice agent is told about the catalogue when a call starts."""

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.commerce import repository
from app.commerce.models import Product
from app.core.fields import FieldType
from app.core.prompts import read_prompt
from app.playbooks.spec import PlaybookSpec

# More would crowd out the rest of the instructions. The lookup tool finds any product.
MOST_PRODUCTS = 100

# With more names, only the first few: they are there so that the agent knows the word it hears.
_MOST_ALIASES = 3

_GOODS = read_prompt("goods.v1")
_NO_GOODS = read_prompt("goods_none.v1")
# Which of the two holds is for the code to say. Told both, a model has to guess.
_ALL = """\
- The business sells nothing else. If they want something that is not in the list, say kindly that \
we do not keep it, name the one or two closest things in the list, or what kind of things we keep \
if nothing is close, and ask whether that would do: "यह तो हम नहीं रखते जी। <name> है, वह चलेगा?", or \
"We don't keep that, sorry. We do have <name>. Would that do?" Do not ask how many, do not say \
that you note it, and leave it out when you sum up. If you are not sure whether it is in the \
list, say that the manager will check."""
_NOT_ALL = """\
- The list is not complete. If they want something that is not in it, do not say that we have it \
or that we do not: say that the manager will check, and note it with how many they want."""


async def stock_note(session: AsyncSession, spec: PlaybookSpec) -> str:
    """Names, units and whether there is any, which is all a caller may learn (SECURITY A6).

    Empty when the call does not ask for products.
    """
    if not any(field.type == FieldType.LINE_ITEMS for field in spec.fields):
        return ""
    return describe_stock(await repository.catalogue(session))


def describe_stock(products: Sequence[Product]) -> str:
    if not products:
        return _NO_GOODS.text.strip()
    # What is missing comes first: saying nothing about it is the mistake that costs a customer.
    shown = sorted(products, key=lambda product: product.available > 0)[:MOST_PRODUCTS]
    return _GOODS.text.strip().format(
        in_stock=_listed([product for product in shown if product.available > 0]),
        out=_listed([product for product in shown if product.available == 0]),
        range=_ALL if len(shown) == len(products) else _NOT_ALL,
    )


def _listed(products: Sequence[Product]) -> str:
    return "; ".join(f"{product.name} ({_unit_and_aliases(product)})" for product in products) or (
        "nothing"
    )


def _unit_and_aliases(product: Product) -> str:
    aliases = ", ".join((product.aliases or [])[:_MOST_ALIASES])
    return f"{product.unit}; also called {aliases}" if aliases else product.unit

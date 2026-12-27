"""What the voice agent is told about the catalogue when a call starts."""

from collections.abc import Sequence

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.commerce import repository
from app.commerce.models import Product
from app.core.fields import FieldType
from app.core.logging import log_failure
from app.core.money import in_rupees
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
list, say that the manager will check. If they ask what such a thing costs, say only that we do \
not keep it.
- If they want something that the list has under "Not in stock now", say so at once, and that we \
will call them when it is back: "यह अभी स्टॉक में नहीं है। आते ही हम आपको कॉल करके पूछ लेंगे।", or the same \
in English. Note it with the number they said, and ask how many only if they gave none. Never say \
when it will be back."""
# Without the promise to call. With it, the agent also gave it for things it knew nothing about.
_NOT_ALL = """\
- The business sells more than this list shows. If they want something that is not in it, you do \
not know whether we have it, so never say that we do not. Begin with: "यह मैनेजर देखकर बताएँगे कि है या \
नहीं।", or "The manager will check whether we have that." Note it with how many they want.
- If they want something that stands under "Not in stock now", say that it is out of stock, and \
that the manager will tell them when it is back. Note it with how many they want."""


async def stock_note(session: AsyncSession, spec: PlaybookSpec) -> str:
    """Names, units, prices and whether there is any, which is all a caller may learn (SECURITY A6).

    Empty when the call does not ask for products. Read when each call starts, so it is never old.
    """
    if not any(field.type == FieldType.LINE_ITEMS for field in spec.fields):
        return ""
    try:
        async with session.begin_nested():
            products = await repository.catalogue(session)
    except SQLAlchemyError as error:
        # The call goes on. Without the list the agent must say that it does not know.
        log_failure("catalogue.unreadable", error)
        products = []
    return describe_stock(products)


def describe_stock(products: Sequence[Product]) -> str:
    if not products:
        return _NO_GOODS.text.strip()
    # What is missing comes first: saying nothing about it is the mistake that costs a customer.
    shown = sorted(products, key=lambda product: product.available > 0)[:MOST_PRODUCTS]
    return _GOODS.text.strip().format(
        in_stock=_listed([product for product in shown if product.available > 0]),
        out=_listed([product for product in shown if product.available == 0]),
        missing=_ALL if len(shown) == len(products) else _NOT_ALL,
    )


def _listed(products: Sequence[Product]) -> str:
    return "; ".join(map(_line, products)) or "nothing"


def _line(product: Product) -> str:
    aliases = ", ".join((product.aliases or [])[:_MOST_ALIASES])
    others = f"; also called {aliases}" if aliases else ""
    unit = product.unit
    paise = product.price_paise
    price = f"{in_rupees(paise)} for one {unit}" if paise else "price not known"
    return f"{product.name} (only by the {unit}; {price}{others})"

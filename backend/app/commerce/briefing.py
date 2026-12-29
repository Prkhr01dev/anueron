"""What the voice agent is told about the catalogue when a call starts."""

from collections.abc import Sequence
from itertools import zip_longest

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.commerce import repository
from app.commerce.models import Product
from app.core.fields import FieldType
from app.core.logging import log_event, log_failure
from app.core.money import in_rupees
from app.core.prompts import read_prompt
from app.evidence.numbers import in_words
from app.playbooks.spec import PlaybookSpec

# A longer list never fits, so no more are tried.
MOST_PRODUCTS = 100

# Tried in this order until the list fits. The names a caller may use go before whole products do.
_ALIASES = (3, 1, 0)

# Sarvam puts variables where a text has {{name}}, and one of them is the manager's number. A name
# from a file must never read like one (SECURITY C12).
_NO_BRACES = str.maketrans("", "", "{}")

_GOODS = read_prompt("goods.v2")
_NO_GOODS = read_prompt("goods_none.v1")
# Which of the two holds is for the code to say. Told both, a model has to guess.
_ALL = """\
- The business sells nothing else. They ask for one thing, as in "<thing> है क्या?", and it is not \
in the list: your turn begins with "<thing> तो हम नहीं रखते जी।", or "We don't keep <thing>, sorry." \
Then offer the closest thing in the list. Do not ask how many or note it. Not sure whether it is \
in the list: the manager will check.
- If they want something under "Not in stock now", say so at once, and that we will call them when \
it is back: "यह अभी स्टॉक में नहीं है। आते ही हम आपको कॉल करके पूछ लेंगे।", or \
"That is out of stock now. We will call you when it is back." Note it with how many they want. \
Never say when it will be back."""
# Without the promise to call. With it, the agent also gave it for things it knew nothing about.
_NOT_ALL = """\
- This list is not complete: some products or other names for them are left out. They ask for one \
thing, as in "<thing> है क्या?", and it is not in the list: you do not know whether we have it, so \
never say that we do not. Your turn begins with "<thing> का मैनेजर देखकर बताएँगे कि है या नहीं।", or \
"The manager will check whether we have <thing>." Then ask how many they want, and note it. Do not \
offer something similar as if it were that.
- If they want something under "Not in stock now", say that it is out of stock, and that the \
manager will tell them when it is back. Note it with how many they want."""


async def stock_note(session: AsyncSession, spec: PlaybookSpec, room: int) -> str:
    """Names, units, prices and whether there is any, which is all a caller may learn (SECURITY A6).

    At most `room` characters. Empty when the call does not ask for products. Read when each call
    starts, so it is never old.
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
    return describe_stock(products, room)


def describe_stock(products: Sequence[Product], room: int) -> str:
    """Leaves out other names first and then products, and tells the agent when it did."""
    if not products:
        return _NO_GOODS.text.strip()
    candidates = _in_turn(products)[:MOST_PRODUCTS]
    for most_aliases in _ALIASES:
        note = _note(candidates, most_aliases, len(products))
        if len(note) <= room:
            return note
    shown = len(candidates)
    while len(note) > room and shown:
        shown -= 1
        note = _note(candidates[:shown], 0, len(products))
    log_event("catalogue.shortened", shown=shown, products=len(products))
    return note


def _in_turn(products: Sequence[Product]) -> list[Product]:
    """One in stock, one not, and so on, so that a cut never takes all of either kind."""
    in_stock = [product for product in products if product.available > 0]
    out = [product for product in products if product.available == 0]
    pairs = zip_longest(in_stock, out)
    return [product for pair in pairs for product in pair if product is not None]


def _note(shown: Sequence[Product], most_aliases: int, total: int) -> str:
    # A caller may use a name that was left out, and must not be told that we do not keep it.
    is_whole = len(shown) == total and all(
        len(product.aliases or []) <= most_aliases for product in shown
    )
    in_stock = _listed([p for p in shown if p.available > 0], most_aliases)
    out = _listed([p for p in shown if p.available == 0], most_aliases)
    return _GOODS.text.strip().format(
        in_stock=in_stock.translate(_NO_BRACES),
        out=out.translate(_NO_BRACES),
        missing=_ALL if is_whole else _NOT_ALL,
    )


def _listed(products: Sequence[Product], most_aliases: int) -> str:
    return "; ".join(_line(product, most_aliases) for product in products) or "nothing"


def _price(paise: int) -> str:
    """In words too: from the digits alone, the model said 1,800 for ₹180 (27 Dec 2026)."""
    rupees, part = divmod(paise, 100)
    words = [f"{in_words(rupees)} रुपये"] if rupees else []
    words += [f"{in_words(part)} पैसे"] if part else []
    return f"{in_rupees(paise)}, {' '.join(words)}"


def _line(product: Product, most_aliases: int) -> str:
    unit = product.unit
    price = _price(product.price_paise) if product.price_paise else None
    if not most_aliases:
        # Half as long, so twice as many products fit.
        return f"{product.name} ({price or 'price not known'}, by the {unit})"
    aliases = ", ".join((product.aliases or [])[:most_aliases])
    others = f"; also called {aliases}" if aliases else ""
    cost = f"{price}, for one {unit}" if price else "price not known"
    return f"{product.name} (only by the {unit}; {cost}{others})"

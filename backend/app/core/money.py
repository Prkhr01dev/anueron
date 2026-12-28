"""Rupees as people write them, kept as whole paise."""

import re
from typing import Annotated

from pydantic import BeforeValidator, Field

# ₹10,00,000 for one unit. More is a slip of the finger.
MOST_PAISE = 100_000_000
_WRITTEN = re.compile(
    r"(?:₹|rs\.?|inr)?\s*(\d+|\d{1,3}(?:,\d{2,3})*,\d{3})(?:\.(\d{1,2}))?", re.IGNORECASE | re.ASCII
)


def _paise(written: object) -> int:
    match = _WRITTEN.fullmatch(str(written).strip())
    if match is None:
        raise ValueError("must be an amount in rupees, such as 450 or 450.50")
    rupees, part = match.groups()
    return int(rupees.replace(",", "")) * 100 + int((part or "").ljust(2, "0"))


def _in_reach(paise: int) -> int:
    if not 0 < paise <= MOST_PAISE:
        raise ValueError("must be more than ₹0 and at most ₹10,00,000")
    return paise


def _in_reach_or_none(paise: int) -> int:
    return paise and _in_reach(paise)


Rupees = Annotated[
    int, BeforeValidator(lambda written: _in_reach(_paise(written)), json_schema_input_type=str)
]
"""Written in rupees, read as paise."""
Charge = Annotated[
    int,
    BeforeValidator(lambda written: _in_reach_or_none(_paise(written)), json_schema_input_type=str),
]
"""Like `Rupees`, but there may be none: 0."""
Paise = Annotated[int, Field(gt=0, le=MOST_PAISE)]


def in_rupees(paise: int) -> str:
    """₹1250 or ₹450.50, without commas: a voice reads this out."""
    rupees, part = divmod(paise, 100)
    return f"₹{rupees}.{part:02}" if part else f"₹{rupees}"

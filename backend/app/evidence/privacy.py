"""What each role may see of a value and the words behind it (SECURITY A4, M6)."""

import re
from collections.abc import Sequence

from app.core.roles import Role
from app.evidence.phones import mask_lines, without_phone_numbers
from app.evidence.schemas import Quote

# An ID can hold a long run of digits by chance.
_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def shown_to(role: Role, value: object, quotes: Sequence[Quote]) -> tuple[object, list[Quote]]:
    """Demo visitors get no phone numbers. Pass all of a value's quotes, in transcript order."""
    if role is not Role.DEMO:
        return value, list(quotes)
    texts = mask_lines([quote.text for quote in quotes])
    return _masked(value), [
        quote.model_copy(update={"text": text}) for quote, text in zip(quotes, texts, strict=True)
    ]


def _masked(value: object) -> object:
    if isinstance(value, str):
        return value if _ID.fullmatch(value) else without_phone_numbers(value)
    if isinstance(value, dict):
        return {key: _masked(each) for key, each in value.items()}
    if isinstance(value, list):
        return [_masked(each) for each in value]
    return value

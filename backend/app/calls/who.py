"""Who was on the phone, in words that are never empty."""

from sqlalchemy import case, func, literal, select
from sqlalchemy.dialects.postgresql import aggregate_order_by

from app.callers.models import SaidName
from app.calls.models import Call, CallSource
from app.contacts.models import Contact

_ENDING = "Number ending "


def number_ending(last4: str) -> str:
    """What `who` says about someone without a name."""
    return f"{_ENDING}{last4}"


# The person, then the shop. Null if the caller named neither.
said_name = (
    select(func.string_agg(SaidName.name, aggregate_order_by(literal(", "), SaidName.kind)))
    .where(SaidName.call_id == Call.id)
    .correlate(Call)
    .scalar_subquery()
)

# For a statement that outer-joins the call's contact. Four digits are all that staff may see of a
# number (SECURITY, section 5).
_line = case(
    (Contact.id.is_not(None), func.concat(_ENDING, Contact.phone_last4)),
    (Call.erased_at.is_not(None), literal("Deleted person")),
    (Call.source == CallSource.BROWSER, literal("Browser test")),
    else_=literal("Hidden number"),
)

# A name said in a call is only a claim, so the line it came from always stands beside it. A name
# that staff saved stands alone.
who = case(
    (Contact.name.is_not(None), Contact.name),
    (said_name.is_not(None), func.concat(said_name, " (", func.lower(_line), ")")),
    else_=_line,
)

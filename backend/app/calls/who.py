"""Who was on the phone, in words that are never empty."""

from sqlalchemy import case, func, literal

from app.calls.models import Call, CallSource
from app.contacts.models import Contact

# For a statement that outer-joins the call's contact. Four digits are all that staff may see of a
# number (SECURITY, section 5). A name said in a call is only a claim, so it does not count here.
who = case(
    (Contact.name.is_not(None), Contact.name),
    (Contact.id.is_not(None), func.concat("Number ending ", Contact.phone_last4)),
    (Call.erased_at.is_not(None), literal("Deleted person")),
    (Call.source == CallSource.BROWSER, literal("Browser test")),
    else_=literal("Hidden number"),
)

"""What a person reads when a value needs them. Plain words, and what to do next."""

from app.core.fields import FieldType
from app.evidence.models import FieldValue, ReviewReason
from app.evidence.schemas import LineItem
from app.playbooks.spec import PlaybookField

_WARNINGS = {
    ReviewReason.NOT_CHECKED: "This has not been checked yet. Listen before you approve.",
    ReviewReason.UNCLEAR: "Part of the answer was not clear. Listen and fill it in.",
    ReviewReason.NO_EVIDENCE: "We could not find where this was said. Listen to the call.",
    ReviewReason.QUOTE_NOT_FOUND: "The quoted words are not in the transcript. Listen to the call.",
    ReviewReason.CONTACT_NOT_HEARD: "Only the assistant said this. The contact's reply is missing.",
    ReviewReason.NOT_HEARD: "The contact was not clearly heard saying this. Listen and correct it.",
    ReviewReason.NOT_ALLOWED: "This is outside what the playbook allows. Correct it.",
    ReviewReason.CHANGED_LATER: "The contact seems to have changed this. Listen and correct it.",
    ReviewReason.NO_MATCH: (
        "This is not in the catalogue, so it was left out. "
        "If you have it under another name, add it."
    ),
    ReviewReason.SEVERAL_MATCHES: "More than one catalogue item fits. Choose the right one.",
    ReviewReason.UNIT_UNCLEAR: "The unit was not said, or differs from the catalogue. Check it.",
    ReviewReason.NOT_SURE: "We are not sure this is what the contact meant. Listen and confirm.",
}


_OTHER_UNIT = "They counted this in another unit than the catalogue. Ask how many, then set it."
_NOT_WHOLE = "Only whole amounts can be saved. Ask what they want, then set it."


# Never the address itself: a warning stays with a decision.
_ADDRESS = "Address: it is not clear where this should go. Listen, then set it or leave it empty."


def warning_for(value: FieldValue, asked: PlaybookField) -> str:
    if asked.type is FieldType.ADDRESS:
        return _ADDRESS
    text = _WARNINGS[value.review_reason or ReviewReason.NOT_CHECKED]
    if not isinstance(value.value, dict):
        return text
    line = LineItem.model_validate(value.value)
    if value.review_reason is ReviewReason.UNIT_UNCLEAR and line.factor is None:
        text = _OTHER_UNIT
    elif value.review_reason is ReviewReason.NOT_ALLOWED and (line.item_quantity or 0) % 1:
        text = _NOT_WHOLE
    return f"{line.name}: {text}" if line.name else text

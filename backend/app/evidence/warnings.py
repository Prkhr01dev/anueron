"""What a person reads when a value needs them. Plain words, and what to do next."""

from app.evidence.models import FieldValue, ReviewReason
from app.evidence.schemas import LineItem

_WARNINGS = {
    ReviewReason.NOT_CHECKED: "This has not been checked yet. Listen before you approve.",
    ReviewReason.UNCLEAR: "Part of the answer was not clear. Listen and fill it in.",
    ReviewReason.NO_EVIDENCE: "We could not find where this was said. Listen to the call.",
    ReviewReason.QUOTE_NOT_FOUND: "The quoted words are not in the transcript. Listen to the call.",
    ReviewReason.CONTACT_NOT_HEARD: "Only the assistant said this. The contact's reply is missing.",
    ReviewReason.NOT_HEARD: "The contact was not clearly heard saying this. Listen and correct it.",
    ReviewReason.NOT_ALLOWED: "This is outside what the playbook allows. Correct it.",
    ReviewReason.CHANGED_LATER: "The contact seems to have changed this. Listen and correct it.",
    ReviewReason.NO_MATCH: "This is not in the catalogue. Choose the right item.",
    ReviewReason.SEVERAL_MATCHES: "More than one catalogue item fits. Choose the right one.",
    ReviewReason.UNIT_UNCLEAR: "The unit was not said, or differs from the catalogue. Check it.",
    ReviewReason.NOT_SURE: "We are not sure this is what the contact meant. Listen and confirm.",
}


def warning_for(value: FieldValue) -> str:
    text = _WARNINGS[value.review_reason or ReviewReason.NOT_CHECKED]
    if isinstance(value.value, dict) and (name := LineItem.model_validate(value.value).name):
        return f"{name}: {text}"
    return text

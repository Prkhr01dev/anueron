"""The fixed wording of every message.

A playbook chooses the template's name. WhatsApp must have approved, under that name and in both
languages, exactly the wording of the event that the playbook announces. {{1}} is the business and
{{2}} is what the person approved.
"""

from app.core.language import Language

WORDING = {
    "order.approved": {
        Language.ENGLISH: "Order confirmed by {{1}}. Items: {{2}}. Thank you.",
        Language.HINDI: "ऑर्डर पक्का हो गया है। {{1}} से सामान: {{2}}। धन्यवाद।",
    },
    "stock.approved": {
        Language.ENGLISH: "Stock updated at {{1}}. Changes: {{2}}. Thank you.",
        Language.HINDI: "स्टॉक बदल दिया गया है। {{1}} में बदलाव: {{2}}। धन्यवाद।",
    },
    "callback.approved": {
        Language.ENGLISH: "Request confirmed by {{1}}. Date: {{2}}. Thank you.",
        Language.HINDI: "अनुरोध पक्का हो गया है। {{1}} की ओर से तारीख: {{2}}। धन्यवाद।",
    },
    "feedback.approved": {
        Language.ENGLISH: "Feedback recorded by {{1}}. It says: {{2}}. Thank you.",
        Language.HINDI: "राय दर्ज हो गई है। {{1}} के लिए राय: {{2}}। धन्यवाद।",
    },
}
# WhatsApp's own names for the languages.
LANGUAGE_CODES = {Language.ENGLISH: "en", Language.HINDI: "hi"}


def render(event: str, language: Language, parameters: list[str]) -> str:
    business, approved = parameters
    before, rest = WORDING[event][language].split("{{1}}")
    between, after = rest.split("{{2}}")
    return f"{before}{business}{between}{approved}{after}"

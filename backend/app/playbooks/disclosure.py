"""The AI and recording notice (SECURITY C4).

It lives in code and has no playbook setting, so no playbook can remove or reword it.
"""

from app.core.language import Language
from app.playbooks.spec import PlaybookSpec

_NOTICE = {
    Language.HINDI: "नमस्ते। आप एक AI असिस्टेंट से बात कर रहे हैं और यह कॉल रिकॉर्ड हो रही है।",
    Language.ENGLISH: "Hello. You are speaking with an AI assistant and this call is recorded.",
}
_PERMISSION = {
    Language.HINDI: "क्या हम बात आगे बढ़ाएँ? आप मना भी कर सकते हैं।",
    Language.ENGLISH: "May we continue? You are free to say no.",
}


def spoken_opening(spec: PlaybookSpec) -> str:
    """The exact first words of every call. Callers must speak this, never `spec.opening` alone."""
    language = spec.languages[0]
    return f"{_NOTICE[language]} {spec.opening} {_PERMISSION[language]}"

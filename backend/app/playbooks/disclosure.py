"""The AI and recording notice (SECURITY C4).

It lives in code. A playbook gives only the business name, so none can remove or reword it.
"""

from app.core.language import Language
from app.playbooks.spec import PlaybookSpec

_NOTICE = {
    Language.HINDI: "नमस्ते, मैं {business} से AI असिस्टेंट बात कर रहा हूँ। यह कॉल रिकॉर्ड हो रही है।",
    Language.ENGLISH: "Hello, I am an AI assistant speaking for {business}. This call is recorded.",
}
_PERMISSION = {
    Language.HINDI: "क्या हम बात आगे बढ़ाएँ? आप मना भी कर सकते हैं।",
    Language.ENGLISH: "May we continue? You are free to say no.",
}
_FULL_STOP = {Language.HINDI: "।", Language.ENGLISH: "."}


def spoken_opening(spec: PlaybookSpec, message: str | None = None) -> str:
    """The exact first words of every call. Callers must speak this, never `spec.opening` alone.

    `message` is the owner's own for one run. It can only follow the notice, and it is spoken
    text: it never reaches the agent's instructions.
    """
    language = spec.languages[0]
    words = [_NOTICE[language].format(business=spec.business_name), spec.opening]
    if message:
        words.append(message if message[-1] in ".!?।…" else message + _FULL_STOP[language])
    return " ".join([*words, _PERMISSION[language]])

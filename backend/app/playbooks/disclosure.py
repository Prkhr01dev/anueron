"""The AI and recording notice (SECURITY C4).

It lives in code. A playbook gives only the business name, so none can remove or reword it.
"""

import re

from app.core.language import Language
from app.playbooks.spec import Direction, PlaybookSpec

# The Hindi lines name no gender, because the voice is chosen in Sarvam's dashboard.
_NOTICE = {
    Language.HINDI: "नमस्ते! मैं {business} का AI असिस्टेंट हूँ। यह कॉल रिकॉर्ड हो रही है।",
    Language.ENGLISH: "Hello! I'm the AI assistant for {business}. This call is being recorded.",
}
_PERMISSION = {
    Language.HINDI: "अभी बात हो सकती है? न चाहें तो बेझिझक मना कर दीजिए।",
    Language.ENGLISH: "Is now a good time to talk? It's fine to say no.",
}
# Someone who called us is not asked whether they want to talk, only shown the way out.
_WAY_OUT = {
    Language.HINDI: "रिकॉर्डिंग ठीक न लगे तो बता दीजिए। नहीं तो बोलिए, क्या मदद करूँ?",
    Language.ENGLISH: "If you'd rather not be recorded, just say so. Otherwise, how can I help?",
}
_FULL_STOP = {Language.HINDI: "।", Language.ENGLISH: "."}
# The notice has just greeted. Older playbooks and some drafts greet once more.
_GREETING = re.compile(r"^(?:नमस्ते|नमस्कार|hello|hi|namaste)(?: जी| ji)?\s*[,.!।]\s*", re.IGNORECASE)


def spoken_opening(spec: PlaybookSpec, message: str | None = None) -> str:
    """The exact first words of every call. Callers must speak this, never `spec.opening` alone.

    `message` is the owner's own for one run. It can only follow the notice, and it is spoken
    text: it never reaches the agent's instructions.
    """
    language = spec.languages[0]
    opening = _GREETING.sub("", spec.opening) or spec.opening
    words = [_NOTICE[language].format(business=spec.business_name), opening]
    if message:
        words.append(message if message[-1] in ".!?।…" else message + _FULL_STOP[language])
    last = _WAY_OUT if spec.direction is Direction.INBOUND else _PERMISSION
    return " ".join([*words, last[language]])

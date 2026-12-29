"""The AI and recording notice (SECURITY C4).

It lives in code. A playbook gives only the business name, so none can remove or reword it.
"""

import re

from app.core.language import Language
from app.playbooks.spec import Direction, PlaybookSpec

# The agent has the name of its voice in Sarvam's dashboard, Shubh, and speaks as a man (DEPLOYMENT,
# "How the agent talks and sounds"). Another voice needs another name here.
_NOTICE = {
    Language.HINDI: (
        "हेलो! मैं शुभ, {business} का AI असिस्टेंट बोल रहा हूँ। नमस्ते। "
        "यह कॉल रिकॉर्ड की जा रही है, ताकि बात सही लिखी जाए।"
    ),
    Language.ENGLISH: (
        "Hello! This is Shubh, the AI assistant for {business}. "
        "This call is recorded, so that we write everything down correctly."
    ),
}
_PERMISSION = {
    Language.HINDI: "अभी बात कर सकते हैं?",
    Language.ENGLISH: "Is now a good time?",
}
# Someone who called us is not asked whether they want to talk, only shown the way out.
_WAY_OUT = {
    Language.HINDI: "न चाहें तो बता दीजिए।",
    Language.ENGLISH: "If you'd rather not be recorded, say so.",
}
_FULL_STOP = {Language.HINDI: "।", Language.ENGLISH: "."}
# The notice has just greeted. Older playbooks and some drafts greet once more.
_GREETING = re.compile(r"^(?:नमस्ते|नमस्कार|hello|hi|namaste)(?: जी| ji)?\s*[,.!।]\s*", re.IGNORECASE)


def spoken_opening(
    spec: PlaybookSpec, message: str | None = None, *, they_called: bool = False
) -> str:
    """The exact first words of every call. Callers must speak this, never `spec.opening` alone.

    `message` is the owner's own for one run. It can only follow the notice, and it is spoken
    text: it never reaches the agent's instructions. `they_called` matters for a playbook that
    works in both directions.
    """
    language = spec.languages[0]
    opening = _GREETING.sub("", spec.opening) or spec.opening
    notice = _NOTICE[language].format(business=spec.business_name)
    said = [opening]
    if message:
        said.append(message if message[-1] in ".!?।…" else message + _FULL_STOP[language])
    if they_called or spec.direction is Direction.INBOUND:
        # Right after the recording it is about. They speak next, so what they can do is last.
        return " ".join([notice, _WAY_OUT[language], *said])
    return " ".join([notice, *said, _PERMISSION[language]])

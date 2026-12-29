"""The AI and recording notice (SECURITY C4).

It lives in code. A playbook gives only the business name, so none can remove or reword it.
"""

import re

from app.core.language import Language
from app.playbooks.spec import Direction, PlaybookSpec

# The agent has the name of its voice in Sarvam's dashboard, Shubh, and speaks as a man (DEPLOYMENT,
# "How the agent talks and sounds"). Another voice needs another name here.
_HELLO = {Language.HINDI: "हेलो! मैं शुभ।", Language.ENGLISH: "Hello! This is Shubh."}
_NOTICE = {
    Language.HINDI: ("नमस्ते, मैं {business} का AI असिस्टेंट बोल रहा हूँ। यह कॉल रिकॉर्ड की जा रही है।"),
    Language.ENGLISH: "I'm the AI assistant for {business}. This call is being recorded.",
}
_PERMISSION = {
    Language.HINDI: "अभी बात कर सकते हैं?",
    Language.ENGLISH: "Is now a good time?",
}
_FULL_STOP = {Language.HINDI: "।", Language.ENGLISH: "."}
# The notice has just greeted. Older playbooks and some drafts greet once more.
_GREETING = re.compile(r"^(?:नमस्ते|नमस्कार|hello|hi|namaste)(?: जी| ji)?\s*[,.!।]\s*", re.IGNORECASE)


def first_words(spec: PlaybookSpec, message: str | None = None) -> str:
    """What the agent says before anybody else speaks. Never `spec.opening` alone.

    Someone who called us says hello back first, and `first_reply` then holds the notice. Someone we
    call hears everything at once, because `message`, the owner's own for one run, may only be
    spoken: it never reaches the agent's instructions.
    """
    if spec.direction is Direction.INBOUND:
        return _HELLO[spec.languages[0]]
    return spoken_opening(spec, message)


def first_reply(spec: PlaybookSpec) -> str | None:
    """What the agent must say as soon as a caller has answered its hello. The model speaks it, so
    unlike `first_words` nothing guarantees it."""
    return _notice_and_opening(spec) if spec.direction is Direction.INBOUND else None


def spoken_opening(spec: PlaybookSpec, message: str | None = None) -> str:
    """The whole beginning of a call, as staff read it."""
    language = spec.languages[0]
    words = [_HELLO[language], _notice_and_opening(spec)]
    if message:
        words.append(message if message[-1] in ".!?।…" else message + _FULL_STOP[language])
    if spec.direction is not Direction.INBOUND:
        words.append(_PERMISSION[language])
    return " ".join(words)


def _notice_and_opening(spec: PlaybookSpec) -> str:
    notice = _NOTICE[spec.languages[0]].format(business=spec.business_name)
    return f"{notice} {_GREETING.sub('', spec.opening) or spec.opening}"

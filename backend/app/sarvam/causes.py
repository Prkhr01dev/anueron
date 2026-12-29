"""Says in plain words why Sarvam could not help, for the person who is waiting for it."""

from app.calls.spending import Cap
from app.core.errors import Unavailable
from app.core.external import ExternalFailure, OutOfCredits

NOT_SET_UP = "The AI is not set up on this server yet. Tell whoever runs this service."
_INCOMPLETE = "Sarvam's AI model started an answer but did not finish it."
_NOT_REACHED = "Sarvam's AI service did not respond."
_FAILING = "Sarvam's AI service has a problem right now."
_REFUSED = (
    "Sarvam refused this server's request. If it happens again, tell whoever runs this service."
)
_UNUSABLE = "Sarvam's AI model gave an answer that could not be used."
_UNKNOWN_CAUSE = "Something went wrong while the AI was answering."
_CAUSES = {
    "model_answer_cut": _INCOMPLETE,
    "model_did_not_answer": "Sarvam's AI model gave no answer.",
    "model_bad_answer": _UNUSABLE,
    "sarvam_bad_reply": _UNUSABLE,
    "sarvam_timeout": _NOT_REACHED,
    "sarvam_unreachable": _NOT_REACHED,
    "sarvam_429": "Sarvam's AI service is getting too many requests. Wait a minute.",
    "sarvam_500": _FAILING,
    "sarvam_502": _FAILING,
    "sarvam_503": _FAILING,
    "sarvam_401": _REFUSED,
    "sarvam_403": _REFUSED,
}


def unavailable(failure: ExternalFailure, what: str, what_now: str) -> Unavailable:
    """`what` is paused by a limit. After any other cause, `what_now` says what to do."""
    if failure.code == Cap.DAILY:
        return Unavailable(
            f"Today's spending limit is reached, so {what} is paused until tomorrow."
            " Everything else keeps working."
        )
    if failure.code in set(Cap):
        return Unavailable(
            f"The spending limit for AI is reached, so {what} is paused. Everything else"
            " keeps working."
        )
    if isinstance(failure, OutOfCredits):
        return Unavailable(f"The Sarvam account has no credits left, so {what} is paused.")
    return Unavailable(f"{_CAUSES.get(failure.code, _UNKNOWN_CAUSE)} {what_now}")

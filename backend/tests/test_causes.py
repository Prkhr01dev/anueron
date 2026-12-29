import pytest

from app.calls.spending import Cap
from app.core.external import ExternalFailure, OutOfCredits, TryAgainLater
from app.sarvam.causes import unavailable

NOW = "Nothing was changed. Try again."


@pytest.mark.parametrize(
    ("failure", "said"),
    [
        (OutOfCredits(Cap.DAILY), "this search is paused until tomorrow"),
        (OutOfCredits(Cap.BUSINESS), "spending limit for AI is reached, so this search is paused"),
        (OutOfCredits("sarvam_402"), "no credits left, so this search is paused"),
        (TryAgainLater("sarvam_429"), f"too many requests. Wait a minute. {NOW}"),
        (TryAgainLater("sarvam_timeout"), f"did not respond. {NOW}"),
        (ExternalFailure("sarvam_401"), "Sarvam refused this server's request."),
        (ExternalFailure("model_did_not_answer"), f"gave no answer. {NOW}"),
    ],
)
def test_each_cause_is_said_in_words(failure: ExternalFailure, said: str) -> None:
    message = str(unavailable(failure, "this search", NOW))
    assert said in message
    assert failure.code not in message


def test_an_unknown_cause_is_not_guessed_and_shows_no_code() -> None:
    message = str(unavailable(ExternalFailure("sarvam_insecure_url"), "this search", NOW))
    assert message == f"Something went wrong while the AI was answering. {NOW}"

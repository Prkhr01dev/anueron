"""What the app shows about its own accuracy. It reads files, and measures nothing."""

from pathlib import Path

from pydantic import ValidationError

from app.core.logging import log_failure
from app.evaluation.consultant import all_rounds
from app.evaluation.inputs import RESULTS
from app.evaluation.report import combine
from app.evaluation.schemas import Accuracy, CallResults


def read_accuracy(folder: Path) -> Accuracy:
    rounds = all_rounds(folder)
    try:
        calls = CallResults.model_validate_json((folder / RESULTS).read_bytes())
    except FileNotFoundError:
        return combine(None, rounds)
    except ValidationError as error:
        # The consultant's results stay readable, and the page says what is wrong.
        log_failure("evaluation.unreadable", error)
        return combine(None, rounds, is_broken=True)
    return combine(calls, rounds)

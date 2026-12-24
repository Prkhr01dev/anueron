from datetime import date
from typing import Annotated

from pydantic import StringConstraints

from app.actions.registry import ActionDefinition
from app.core.fields import FieldType
from app.core.schemas import Schema
from app.core.text import OneLine


class LogFeedbackInput(Schema):
    comment: Annotated[OneLine, StringConstraints(max_length=2000)]


class RequestCallbackInput(Schema):
    callback_on: date


CALL_ACTIONS = (
    ActionDefinition(
        "log_feedback",
        FieldType.TEXT,
        "feedback.approved",
        LogFeedbackInput,
        lambda feedback: feedback.comment,
    ),
    ActionDefinition(
        "request_callback",
        FieldType.DATE,
        "callback.approved",
        RequestCallbackInput,
        lambda callback: callback.callback_on,
    ),
)

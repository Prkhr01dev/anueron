from collections.abc import Sequence
from datetime import date
from typing import Annotated

from pydantic import StringConstraints
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import Proposal
from app.actions.registry import ActionDefinition
from app.core.fields import FieldType
from app.core.schemas import Schema
from app.core.text import OneLine


class LogFeedbackInput(Schema):
    comment: Annotated[OneLine, StringConstraints(max_length=2000)]


class RequestCallbackInput(Schema):
    callback_on: date


async def _describe_feedback(_: AsyncSession, inputs: Sequence[LogFeedbackInput]) -> list[str]:
    return [feedback.comment for feedback in inputs]


async def _describe_callback(_: AsyncSession, inputs: Sequence[RequestCallbackInput]) -> list[str]:
    return [callback.callback_on.strftime("%d-%m-%Y") for callback in inputs]


CALL_ACTIONS = (
    ActionDefinition(
        "log_feedback",
        "Keeps one written comment with the call. Nothing else changes.",
        FieldType.TEXT,
        "feedback.approved",
        LogFeedbackInput,
        lambda feedback: feedback.comment,
        lambda values: {"comment": values[0]},
        _describe_feedback,
        mentions=lambda q: Proposal.payload["comment"].astext.icontains(q, autoescape=True),
    ),
    ActionDefinition(
        "request_callback",
        "Marks a day on which a person from the business will call or visit.",
        FieldType.DATE,
        "callback.approved",
        RequestCallbackInput,
        lambda callback: callback.callback_on,
        lambda values: {"callback_on": values[0]},
        _describe_callback,
    ),
)

"""Sarvam's language models (`api.sarvam.ai`): answers as typed JSON, and Prism's yes or no."""

import json
from collections.abc import Awaitable, Callable, Mapping
from typing import Annotated

import httpx
from pydantic import BaseModel, Field, NonNegativeInt, ValidationError
from sarvamai import AsyncSarvamAI
from sarvamai.core.api_error import ApiError
from sarvamai.core.request_options import RequestOptions

from app.core.config import SarvamAccount
from app.core.db import JsonObject
from app.core.external import ExternalFailure, TryAgainLater
from app.sarvam.http import external_errors, http_client
from app.sarvam.usage import Price, Purpose, Spending

# Checked on 25 Dec 2026. The first is introductory, until the end of the year.
_PRICES = {"sarvam-105b": Price(input=10, output=25), "sarvam-prism": Price(input=4, output=0)}
# Doubled once if the answer is cut. 4096 is the most that Sarvam's Starter plan allows.
_MAX_TOKENS = 2048
# Retrying is the job's decision, because only it knows how many attempts are left.
_OPTIONS = RequestOptions(max_retries=0, timeout_in_seconds=120)


class _Reply(BaseModel):
    @property
    def tokens(self) -> tuple[int, int]:
        """Read and written, as billed."""
        raise NotImplementedError


class _Message(BaseModel):
    content: str | None = None


class _Choice(BaseModel):
    message: _Message
    finish_reason: str | None = None


class _ChatUsage(BaseModel):
    prompt_tokens: NonNegativeInt
    completion_tokens: NonNegativeInt


class _ChatReply(_Reply):
    choices: Annotated[list[_Choice], Field(min_length=1)]
    usage: _ChatUsage

    @property
    def tokens(self) -> tuple[int, int]:
        return self.usage.prompt_tokens, self.usage.completion_tokens


class _Probability(BaseModel):
    noul: Annotated[float, Field(ge=0, le=1)]


class _DecisionUsage(BaseModel):
    input_tokens: NonNegativeInt


class _DecisionReply(_Reply):
    answers: dict[str, _Probability]
    usage: _DecisionUsage

    @property
    def tokens(self) -> tuple[int, int]:
        return self.usage.input_tokens, 0


class LanguageModels:
    def __init__(
        self,
        account: SarvamAccount,
        spending: Spending,
        *,
        chat_model: str,
        decision_model: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if unpriced := {chat_model, decision_model} - _PRICES.keys():
            raise ValueError(f"Add a price for {unpriced}, or its cost would not be counted")
        self.chat_model = chat_model
        self._decision_model = decision_model
        self._spending = spending
        self._http = http_client(transport)
        self._sdk = AsyncSarvamAI(
            api_subscription_key=account.speech_key.get_secret_value(), httpx_client=self._http
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def write_json[Shape: BaseModel](
        self, shape: type[Shape], instructions: str, data: JsonObject, purpose: Purpose
    ) -> Shape:
        """`data` may hold untrusted text, so it is sent apart from the instructions."""
        text, finished = await self._chat(shape, instructions, data, purpose, _MAX_TOKENS)
        if finished == "length":
            text, finished = await self._chat(shape, instructions, data, purpose, _MAX_TOKENS * 2)
        if finished == "length":
            raise ExternalFailure("model_answer_cut")
        if finished != "stop" or text is None:
            raise ExternalFailure("model_did_not_answer")
        try:
            return shape.model_validate_json(text)
        except ValidationError:
            raise TryAgainLater("model_bad_answer") from None

    async def probabilities(
        self, state: JsonObject, questions: Mapping[str, JsonObject], purpose: Purpose
    ) -> dict[str, float]:
        """How likely "yes" is for each question, by the question's own key."""

        async def ask() -> BaseModel:
            reply: BaseModel = await self._sdk.decisions.create(
                model=self._decision_model,
                state=state,
                questions={
                    key: {"type": "noul", "instructions": question}
                    for key, question in questions.items()
                },
                request_options=_OPTIONS,
            )
            return reply

        reply = await self._pay(
            self._decision_model, purpose, _size(state, questions), 0, ask, _DecisionReply
        )
        if reply.answers.keys() != questions.keys():
            raise TryAgainLater("sarvam_bad_reply")
        return {key: answer.noul for key, answer in reply.answers.items()}

    async def _chat(
        self,
        shape: type[BaseModel],
        instructions: str,
        data: JsonObject,
        purpose: Purpose,
        max_tokens: int,
    ) -> tuple[str | None, str | None]:
        schema = shape.model_json_schema()

        async def ask() -> BaseModel:
            reply: BaseModel = await self._sdk.chat.completions_v2(
                model=self.chat_model,
                messages=[
                    {"role": "system", "content": instructions},
                    {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": "answer", "strict": True, "schema": schema},
                },
                reasoning_effort="low",
                temperature=0,
                max_tokens=max_tokens,
                request_options=_OPTIONS,
            )
            return reply

        size = _size(instructions, data, schema)
        reply = await self._pay(self.chat_model, purpose, size, max_tokens, ask, _ChatReply)
        return reply.choices[0].message.content, reply.choices[0].finish_reason

    async def _pay[Reply: _Reply](
        self,
        model: str,
        purpose: Purpose,
        max_input: int,
        max_output: int,
        ask: Callable[[], Awaitable[BaseModel]],
        reply_type: type[Reply],
    ) -> Reply:
        price = _PRICES[model]
        reservation = await self._spending.reserve(
            model, purpose, price.paise(max_input, max_output)
        )
        try:
            with external_errors():
                answer = await ask()
            reply = reply_type.model_validate(answer.model_dump())
        except (ApiError, ValidationError):
            # It was probably billed, so the worst case stays.
            raise TryAgainLater("sarvam_bad_reply") from None
        except ExternalFailure as failure:
            if failure.code.startswith("sarvam_4"):
                await self._spending.settle(reservation, cost_paise=0)
            raise
        read, written = reply.tokens
        await self._spending.settle(
            reservation,
            cost_paise=price.paise(read, written),
            input_tokens=read,
            output_tokens=written,
        )
        return reply


def _size(*parts: object) -> int:
    """In bytes: a token is never shorter than one, so this counts more than will be billed."""
    return sum(len(json.dumps(part, ensure_ascii=False).encode()) for part in parts)

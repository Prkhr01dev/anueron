"""Sarvam's language models (`api.sarvam.ai`): answers as typed JSON, and Prism's yes or no."""

import json
from collections.abc import Awaitable, Callable, Mapping, Sequence
from functools import partial
from itertools import batched
from typing import Annotated

import httpx
from pydantic import BaseModel, Field, FiniteFloat, NonNegativeInt, ValidationError
from sarvamai import AsyncSarvamAI
from sarvamai.core.api_error import ApiError
from sarvamai.core.request_options import RequestOptions

from app.core.config import SarvamAccount
from app.core.db import JsonObject
from app.core.external import ExternalFailure, TryAgainLater
from app.sarvam.http import external_errors, http_client
from app.sarvam.shapes import schema_of
from app.sarvam.usage import Price, Purpose, Spending

# Checked on 26 Dec 2026. The first two are introductory, until the end of the year.
_PRICES = {
    "sarvam-105b-conversations": Price(input=10, output=25, cached=0.25),
    "sarvam-105b": Price(input=10, output=25, cached=0.25),
    "sarvam-prism": Price(input=4, output=0),
    "embeddinggemma-2": Price(input=2, output=0),
}
# The SDK has no method for it yet.
_EMBEDDINGS = "https://api.sarvam.ai/v2/embeddings"
# Sarvam names no limit for one request, so a long call is sent in parts.
_TEXTS_PER_REQUEST = 50
# Doubled once if a real answer is cut. 4096 is the most that Sarvam's Starter plan allows.
_MAX_TOKENS = 2048
_MAX_ATTEMPTS = 3
# This many blank characters at the end of a cut answer mean that it ran on.
_BLANK_END = 40
# How strongly to hold a model back from repeating itself.
AGAINST_RUNNING_ON = 0.3
# People write to the assistant many seconds apart. An open connection saved about 0.1 s of the
# next answer (26 Dec 2026).
_KEEP_OPEN = 90
# Retrying is the job's decision, because only it knows how many attempts are left.
_OPTIONS = RequestOptions(max_retries=0, timeout_in_seconds=120)


class _Reply(BaseModel):
    @property
    def tokens(self) -> tuple[int, int]:
        """Read and written, as billed."""
        raise NotImplementedError

    @property
    def cached(self) -> int:
        """How many of those it read were already known from an earlier request."""
        return 0


class _Message(BaseModel):
    content: str | None = None


class _Choice(BaseModel):
    message: _Message
    finish_reason: str | None = None


class _PromptDetails(BaseModel):
    cached_tokens: NonNegativeInt | None = None


class _ChatUsage(BaseModel):
    prompt_tokens: NonNegativeInt
    completion_tokens: NonNegativeInt
    prompt_tokens_details: _PromptDetails | None = None


class _ChatReply(_Reply):
    choices: Annotated[list[_Choice], Field(min_length=1)]
    usage: _ChatUsage

    @property
    def tokens(self) -> tuple[int, int]:
        return self.usage.prompt_tokens, self.usage.completion_tokens

    @property
    def cached(self) -> int:
        details = self.usage.prompt_tokens_details
        return min((details and details.cached_tokens) or 0, self.usage.prompt_tokens)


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


class _Vector(BaseModel):
    index: int
    embedding: Annotated[list[FiniteFloat], Field(min_length=768, max_length=768)]


class _InputUsage(BaseModel):
    prompt_tokens: NonNegativeInt


class _VectorReply(_Reply):
    data: list[_Vector]
    usage: _InputUsage

    @property
    def tokens(self) -> tuple[int, int]:
        return self.usage.prompt_tokens, 0


class LanguageModels:
    def __init__(
        self,
        account: SarvamAccount,
        spending: Spending,
        *,
        chat_model: str,
        decision_model: str,
        embedding_model: str = "embeddinggemma-2",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if unpriced := {chat_model, decision_model, embedding_model} - _PRICES.keys():
            raise ValueError(f"Add a price for {unpriced}, or its cost would not be counted")
        self.chat_model = chat_model
        self.embedding_model = embedding_model
        self._decision_model = decision_model
        self._spending = spending
        self._http = http_client(transport, keep_open=_KEEP_OPEN)
        self._key = account.speech_key
        self._sdk = AsyncSarvamAI(
            api_subscription_key=self._key.get_secret_value(), httpx_client=self._http
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def write_json[Shape: BaseModel](
        self,
        shape: type[Shape],
        instructions: str,
        data: JsonObject,
        purpose: Purpose,
        *,
        penalty: float = 0,
    ) -> Shape:
        """`data` may hold untrusted text, so it is sent apart from the instructions.

        A `penalty` for repeating stops answers that run on in line breaks. It also makes the model
        copy worse, so do not ask for it where words are quoted (both measured on 26 Dec 2026).
        The last attempt after an answer that ran on always has it: two short calls without an order
        ran on 8 times out of 8 without it, and never in 8 with it (29 Dec 2026). A misquote only
        goes to a person.
        """
        ask = partial(self._chat, shape, instructions, data, purpose)
        room, attempts = _MAX_TOKENS, 1
        text, finished = await ask(penalty, room)
        while finished == "length":
            ran_on = _ends_blank(text)
            if attempts == _MAX_ATTEMPTS or (room > _MAX_TOKENS and not ran_on):
                raise ExternalFailure("model_answer_cut")
            if not ran_on:
                room = _MAX_TOKENS * 2
            attempts += 1
            if ran_on and attempts == _MAX_ATTEMPTS:
                penalty = max(penalty, AGAINST_RUNNING_ON)
            text, finished = await ask(penalty, room)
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

    async def embed(self, texts: Sequence[str], purpose: Purpose) -> list[list[float]]:
        """One unit vector for each text, in order. Each text needs its task prefix already."""
        vectors: list[list[float]] = []
        for part in batched(texts, _TEXTS_PER_REQUEST):
            vectors += await self._embed(part, purpose)
        return vectors

    async def _embed(self, texts: Sequence[str], purpose: Purpose) -> list[list[float]]:
        async def ask() -> BaseModel:
            reply = await self._http.post(
                _EMBEDDINGS,
                headers={"api-subscription-key": self._key.get_secret_value()},
                json={"model": self.embedding_model, "input": texts},
            )
            return _VectorReply.model_validate_json(reply.content)

        reply = await self._pay(self.embedding_model, purpose, _size(texts), 0, ask, _VectorReply)
        by_place = {each.index: each.embedding for each in reply.data}
        if by_place.keys() != set(range(len(texts))) or len(reply.data) != len(texts):
            raise TryAgainLater("sarvam_bad_reply")
        return [by_place[place] for place in range(len(texts))]

    async def _chat(
        self,
        shape: type[BaseModel],
        instructions: str,
        data: JsonObject,
        purpose: Purpose,
        penalty: float,
        max_tokens: int,
    ) -> tuple[str | None, str | None]:
        schema = schema_of(shape)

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
                frequency_penalty=penalty,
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
            cost_paise=price.paise(read, written, cached=reply.cached),
            input_tokens=read,
            output_tokens=written,
        )
        return reply


def _ends_blank(text: str | None) -> bool:
    """About 1 in 12 drafts ran on in spaces and line breaks until it was cut (29 Dec 2026).

    More room never helps then, but asking again mostly does.
    """
    return text is not None and text != "" and not text[-_BLANK_END:].strip()


def _size(*parts: object) -> int:
    """In bytes: a token is never shorter than one, so this counts more than will be billed."""
    return sum(len(json.dumps(part, ensure_ascii=False).encode()) for part in parts)

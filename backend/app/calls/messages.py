"""The rules of the relay: which messages may pass between a browser and Sarvam, and in what form.

Every message is rebuilt from the fields below, so nothing else can slip through. Sarvam's shapes
are those of `@sarvam/voice-agents-sdk` 0.0.42.
"""

import json
import time
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from app.calls.incoming_schemas import Briefing
from app.core.fields import FieldType
from app.core.language import Language
from app.core.logging import log_event
from app.core.prompts import read_prompt
from app.playbooks.disclosure import first_reply, first_words
from app.playbooks.spec import ChoiceField, PlaybookField, PlaybookSpec
from app.sarvam.agents import InteractionId

# By the language of the opening. Hindi examples alone pulled an English call into Hindi.
_MANNERS = {
    Language.HINDI: read_prompt("call_manners.v5"),
    Language.ENGLISH: read_prompt("call_manners_english.v4"),
}

# Beside the question itself. Further up, in the goal, the agent did not follow it (27 Dec 2026).
_BESIDE = {
    FieldType.LINE_ITEMS: read_prompt("amounts.v1"),
    FieldType.ADDRESS: read_prompt("address.v2"),
}

_FIRST_REPLY = read_prompt("first_reply.v1")
_CALL_BACK, _TRANSFER = read_prompt("hand_over_callback.v1"), read_prompt("hand_over_transfer.v1")

# Sarvam's record of a call shows a variable cut after 4,096 characters, and the agent then did not
# know the goods (27 Dec 2026). Its docs name no limit, so every variable stays below that.
MAX_VARIABLE = 3_900

# About one and a half seconds of audio. The SDK sends far smaller pieces.
MAX_BROWSER_MESSAGE = 64_000


class _FromBrowser(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    origin: Literal["client"]
    timestamp: float


class _AudioIn(_FromBrowser):
    type: Literal["client.media.audio_chunk"]
    audio_base64: Annotated[str, Field(pattern=r"^[A-Za-z0-9+/]*={0,2}$")]
    format: Literal["audio/wav"]
    sample_rate: Literal[16_000]


class _Pong(_FromBrowser):
    type: Literal["client.system.pong"]
    event_id: int


class BrowserEnd(_FromBrowser):
    type: Literal["client.action.interaction_end"]


class BrowserStart(BaseModel):
    """The SDK always sends one. The server has already sent its own, so this is only dropped."""

    type: Literal["client.action.interaction_start"]


class _FromSarvam(BaseModel):
    """Unlike the browser's, new fields are allowed here, and left out."""

    origin: Literal["server"]
    timestamp: float


class AudioOut(_FromSarvam):
    type: Literal["server.media.audio_chunk"]
    audio_base64: str
    format: str
    sample_rate: int | None = None
    status: str


class _Transcription(_FromSarvam):
    type: Literal["server.event.transcription"]
    role: Literal["user", "bot"]
    content: str


class _Ping(_FromSarvam):
    type: Literal["server.system.ping"]
    event_id: int


class _Signal(_FromSarvam):
    type: Literal[
        "server.event.user_interrupt",
        "server.event.user_speech_start",
        "server.event.user_speech_end",
    ]


class Connected(_FromSarvam):
    type: Literal["server.action.interaction_connected"]
    # It becomes part of a URL later, so its form is checked here: a date, then an ID with a time.
    interaction_id: InteractionId
    reference_id: str

    def under_our_id(self, call_id: UUID) -> "Connected":
        """Sarvam's own IDs stay on the server."""
        ours = {"interaction_id": str(call_id), "reference_id": str(call_id)}
        return self.model_copy(update=ours)


class Ended(_FromSarvam):
    type: Literal["server.action.interaction_end"]


FromBrowser = _AudioIn | _Pong | BrowserEnd | BrowserStart
FromSarvam = AudioOut | _Transcription | _Ping | _Signal | Connected | Ended

_from_browser = TypeAdapter[FromBrowser](Annotated[FromBrowser, Field(discriminator="type")])
_from_sarvam = TypeAdapter[FromSarvam](Annotated[FromSarvam, Field(discriminator="type")])


class NotAllowed(Exception):
    """The browser sent something the SDK never sends."""


def from_browser(text: str) -> FromBrowser:
    if len(text) > MAX_BROWSER_MESSAGE:
        raise NotAllowed
    try:
        return _from_browser.validate_json(text)
    except ValidationError:
        raise NotAllowed from None


def from_sarvam(data: str | bytes) -> FromSarvam | None:
    """Tool calls, variables and types we do not know are left out."""
    try:
        return _from_sarvam.validate_json(data)
    except ValidationError as error:
        # A type we do know has changed its form. Names of fields only, never their content.
        for problem in error.errors(include_input=False, include_url=False):
            if problem["type"] != "union_tag_invalid":
                field = ".".join(map(str, problem["loc"]))
                log_event("call.message_unreadable", field=field, problem=problem["type"])
        return None


def start_message(
    spec: PlaybookSpec, business_id: UUID, message: str | None = None, stock: str = ""
) -> str:
    """Written here and never by the browser, so nobody can remove the AI notice (SECURITY C4)."""
    return _client_message(
        "client.action.interaction_start",
        initial_bot_message=first_words(spec, message),
        initial_language_name=spec.languages[0].spoken_name,
        # For the product lookup tool, which must send it back. The model has no use for it.
        agent_variables={"business": str(business_id), **agent_variables(spec, stock)},
    )


def briefing(
    spec: PlaybookSpec,
    business_id: UUID,
    message: str | None = None,
    stock: str = "",
    manager_phone: str = "",
) -> Briefing:
    """What the `on_start` hook gets. For a browser call it repeats the start message."""
    return Briefing(
        opening=first_words(spec, message),
        business=str(business_id),
        manager_phone=manager_phone,
        **agent_variables(spec, stock, has_manager=bool(manager_phone)),
    )


def end_message() -> str:
    return _client_message("client.action.interaction_end")


def _client_message(type_: str, **fields: object) -> str:
    message = {"type": type_, "origin": "client", "timestamp": time.time(), **fields}
    return json.dumps(message, ensure_ascii=False)


def agent_variables(
    spec: PlaybookSpec, stock: str = "", *, has_manager: bool = False
) -> dict[str, str]:
    """The names used in `prompts/voice_agent.v5.md`, each at most `MAX_VARIABLE` long.

    `has_manager`: whether a person's phone is set for this call. Only a phone call can have one.

    `stock` comes right after the job and may take `room_for_stock`. How to talk goes with the
    questions, so a release changes it for every call, whatever instructions Sarvam's agent has.
    """
    return {
        "goal": f"{_job(spec)}\n\n{stock}" if stock else _job(spec),
        "questions": _questions(spec),
        "hand_over_when": "\n".join(
            _clipped([f"- {rule}" for rule in spec.hand_over_when], MAX_VARIABLE)
        ),
        "hand_over_how": (_TRANSFER if has_manager else _CALL_BACK).text.strip(),
        "languages": ", ".join(language.spoken_name for language in spec.languages),
    }


def room_for_stock(spec: PlaybookSpec) -> int:
    return MAX_VARIABLE - len(_job(spec)) - len("\n\n")


def _job(spec: PlaybookSpec) -> str:
    job = f"You speak for {spec.business_name}. {spec.goal}"
    reply = first_reply(spec)
    if reply is None:
        return job
    # Before the job, as the notice comes before everything else (SECURITY C4).
    rule = _FIRST_REPLY.text.strip().replace("{{hello}}", first_words(spec))
    return f"{rule.replace('{{reply}}', reply)}\n{job}"


def _questions(spec: PlaybookSpec) -> str:
    """The questions first, then as many of the rules on talking as still fit."""
    # Once for each type: a second question about goods needs no second copy.
    first = {field.type: field.key for field in reversed(spec.fields)}
    beside = {first[type_]: rule.text.rstrip() for type_, rule in _BESIDE.items() if type_ in first}
    intro = []
    if len(spec.languages) > 1:
        # Written in one language, they pulled the agent back into it in the middle of a call.
        intro.append("Ask each one in the language they are speaking now, whatever it is in here.")
    notes = sum(len(text) + 1 for text in [*intro, *beside.values()])
    asked = _clipped(
        [_question(number, field) for number, field in enumerate(spec.fields, start=1)],
        MAX_VARIABLE - notes,
    )
    lines = list(intro)
    for field, question in zip(spec.fields, asked, strict=True):
        lines.append(question)
        if rule := beside.get(field.key):
            lines.append(rule)
    text = "\n".join(lines)
    left_out = 0
    # The most important rules stand first in the file.
    for rule in ["", *_MANNERS[spec.languages[0]].text.strip().splitlines()]:
        if left_out or len(text) + 1 + len(rule) > MAX_VARIABLE:
            left_out += 1
        else:
            text += f"\n{rule}"
    if left_out:
        log_event("call.manners_shortened", left_out=left_out)
    return text


def _question(number: int, field: PlaybookField) -> str:
    need = "required" if field.required else "optional"
    choices = f" Choices: {'; '.join(field.options)}." if isinstance(field, ChoiceField) else ""
    return f"{number}. {field.ask} ({need}){choices}"


def _clipped(lines: list[str], room: int) -> list[str]:
    """Shortens only the longest lines, and only if together they take more than `room`."""
    longest = max(map(len, lines))
    while sum(min(len(line), longest) + 1 for line in lines) > room:
        longest -= 1
    return [line if len(line) <= longest else f"{line[: longest - 1]}…" for line in lines]

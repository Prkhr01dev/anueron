"""The rules of the relay: which messages may pass between a browser and Sarvam, and in what form.

Every message is rebuilt from the fields below, so nothing else can slip through. Sarvam's shapes
are those of `@sarvam/voice-agents-sdk` 0.0.42.
"""

import json
import time
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from app.core.fields import FieldType
from app.core.language import Language
from app.core.logging import log_event
from app.core.prompts import read_prompt
from app.playbooks.disclosure import spoken_opening
from app.playbooks.spec import ChoiceField, PlaybookSpec
from app.sarvam.agents import InteractionId

# By the language of the opening. Hindi examples alone pulled an English call into Hindi.
_MANNERS = {
    Language.HINDI: read_prompt("call_manners.v3"),
    Language.ENGLISH: read_prompt("call_manners_english.v2"),
}
_LAST_CHECK = read_prompt("last_check.v1")

# Beside the question itself. Further up, in the goal, the agent did not follow it (27 Dec 2026).
_BESIDE = {
    FieldType.LINE_ITEMS: read_prompt("amounts.v1"),
    FieldType.ADDRESS: read_prompt("address.v1"),
}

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
        initial_bot_message=spoken_opening(spec, message),
        initial_language_name=spec.languages[0].spoken_name,
        # For the product lookup tool, which must send it back. The model has no use for it.
        agent_variables={"business": str(business_id), **agent_variables(spec, stock)},
    )


def end_message() -> str:
    return _client_message("client.action.interaction_end")


def _client_message(type_: str, **fields: object) -> str:
    message = {"type": type_, "origin": "client", "timestamp": time.time(), **fields}
    return json.dumps(message, ensure_ascii=False)


def agent_variables(spec: PlaybookSpec, stock: str = "") -> dict[str, str]:
    """The names used in `prompts/voice_agent.v4.md`.

    How to talk and `stock` are part of the goal, so a release changes them for every call, whatever
    instructions the agent in Sarvam's dashboard has.
    """
    goal = f"You speak for {spec.business_name}. {spec.goal}"
    parts = [goal, _MANNERS[spec.languages[0]].text.strip(), stock]
    if Language.ENGLISH in spec.languages and len(spec.languages) > 1:
        # Last, because the Hindi lines about goods pulled an English answer back into Hindi.
        parts.append(_LAST_CHECK.text.strip())
    return {
        "goal": "\n\n".join(part for part in parts if part),
        "questions": "\n".join(_questions(spec)),
        "hand_over_when": "\n".join(f"- {rule}" for rule in spec.hand_over_when),
        "languages": ", ".join(language.spoken_name for language in spec.languages),
    }


def _questions(spec: PlaybookSpec) -> list[str]:
    lines = []
    if len(spec.languages) > 1:
        # Written in one language, they pulled the agent back into it in the middle of a call.
        lines.append("Ask each one in the language they are speaking now, whatever it is in here.")
    for number, field in enumerate(spec.fields, start=1):
        need = "required" if field.required else "optional"
        choices = f" Choices: {'; '.join(field.options)}." if isinstance(field, ChoiceField) else ""
        lines.append(f"{number}. {field.ask} ({need}){choices}")
        if rule := _BESIDE.get(field.type):
            lines.append(rule.text.rstrip())
    return lines

"""Sarvam Voice Agents (`apps.sarvam.ai`): live calls and their recordings."""

import re
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import IO, Annotated
from urllib.parse import urlencode, urlsplit
from uuid import UUID

import httpx
from pydantic import AfterValidator, BaseModel, Field, ValidationError
from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import InvalidHandshake

from app.core.config import OutboundLine, SarvamAccount
from app.core.external import ExternalFailure, OutOfCredits, TryAgainLater, UnclearResult
from app.core.logging import log_event
from app.sarvam.http import external_errors, http_client

SAMPLE_RATE = 16_000
MAX_RECORDING_BYTES = 50_000_000
_API = "https://apps.sarvam.ai/api"
_MAX_MESSAGE_BYTES = 1_000_000
_SARVAM_HOST = re.compile(r"(?:[a-z0-9-]+\.)*sarvam\.ai")

_PAGE, _MAX_PAGES = 100, 10
MOST_LISTED = _PAGE * _MAX_PAGES

# The names in a request to ring someone, and the usual reasons to refuse one.
_REFUSAL_WORDS = re.compile(
    r"""\b(?:
    app_config | app_id | app_version | connection_config | connection_id | agent_phone_number
    | agent_variables | app_overrides | initial_bot_message | initial_language_name
    | user_config | user_phone_number | webhook_config | url | metadata | opening | business
    | goal | questions | hand_over_when | hand_over_how | languages | manager_phone | agent
    | version | connection | variable | variables | language | webhook | phone | number
    | deployment | campaign | provider | telephony | outbound | inbound | credits | balance
    | plan | kyc | concurrency | invalid | missing | required | unknown | unsupported
    | undefined | unexpected | extra | allowed | permitted | supported | found | exist
    | exists | inactive | disabled | expired | blocked | verified | verification | format
    | match | length | long | short | empty | string | integer | type | limit | exceeded | not
    | dnd
    )\b""",
    re.VERBOSE,
)

Connect = Callable[[str], Awaitable[ClientConnection]]


# It becomes part of a URL, so its form is checked: a date, then an ID that may hold a time.
InteractionId = Annotated[str, Field(pattern=r"^[0-9]{8}/[A-Za-z0-9_:-]{1,100}$")]
# The interactions list leaves out the offset of its UTC times. Webhooks send it.
SarvamTime = Annotated[
    datetime, AfterValidator(lambda time: time if time.tzinfo else time.replace(tzinfo=UTC))
]


class _SignedUrl(BaseModel):
    url: str


class Transfer(BaseModel):
    """One time the agent handed the call to a person. Their number comes too, and is left out."""

    status: str


class Interaction(BaseModel):
    """One finished conversation, by phone or browser. `user_contact` is a full phone number."""

    interaction_id: InteractionId
    user_identifier: str | None = None
    user_contact: str | None = None
    bot_contact_identifier: str | None = None
    channel_direction: str | None = None
    deployment_id: str | None = None
    start_datetime: SarvamTime | None = None
    end_datetime: SarvamTime | None = None
    forwarded_calls: list[Transfer] = []


class Attempt(BaseModel):
    """One dialling, answered or not. `user_contact` is a full phone number."""

    attempt_id: str
    interaction_id: InteractionId | None = None
    user_contact: str | None = None
    connectivity_status: str | None = None
    duration_in_seconds: float | None = None
    channel_direction: str | None = None
    attempted_at: SarvamTime | None = None
    end_datetime: SarvamTime | None = None


class _Listed(BaseModel):
    items: list[dict[str, object]]


class _Accepted(BaseModel):
    attempt_id: Annotated[str, Field(min_length=1, max_length=200)]


@dataclass(frozen=True)
class PhoneCall:
    """One request to ring one person."""

    to: str
    first_words: str
    language: str
    variables: Mapping[str, str]
    webhook_url: str
    webhook_metadata: Mapping[str, str]


class _ConnectOnce(connect):
    """The library follows redirects, which would lead past the host check."""

    def process_redirect(self, exc: Exception) -> Exception:
        return exc


async def _connect(url: str) -> ClientConnection:
    return await _ConnectOnce(url, max_size=_MAX_MESSAGE_BYTES, open_timeout=10, close_timeout=2)


class VoiceAgents:
    def __init__(
        self,
        account: SarvamAccount,
        transport: httpx.AsyncBaseTransport | None = None,
        connect: Connect = _connect,
    ) -> None:
        self._account = account
        self._connect = connect
        key = account.agents_key.get_secret_value()
        self._http = http_client(transport, {"X-API-Key": key})

    async def aclose(self) -> None:
        await self._http.aclose()

    @asynccontextmanager
    async def call(self, call_id: UUID) -> AsyncIterator[ClientConnection]:
        url = await self._signed_url()
        params = {
            "user_identifier": str(call_id),
            "user_identifier_type": "custom",
            # The Python SDK uses the first name and the JavaScript one the other two.
            "sample_rate": SAMPLE_RATE,
            "input_sample_rate": SAMPLE_RATE,
            "output_sample_rate": SAMPLE_RATE,
            "interaction_type": "call",
        }
        # Appended as text, because rebuilding the query could break its signature.
        separator = "&" if "?" in url else "?"
        try:
            connection = await self._connect(f"{url}{separator}{urlencode(params)}")
        except (OSError, InvalidHandshake):
            raise ExternalFailure("sarvam_call_refused") from None
        try:
            yield connection
        finally:
            await connection.close()

    async def _signed_url(self) -> str:
        account = self._account
        agent = f"orgs/{account.org_id}/workspaces/{account.workspace_id}/apps/{account.agent_id}"
        params: dict[str, str | int] = {"interaction_type": "call"}
        if account.agent_version:
            params["version"] = account.agent_version
        with external_errors():
            reply = await self._http.get(f"{_API}/app-runtime/{agent}/url", params=params)
        try:
            url = _SignedUrl.model_validate_json(reply.content).url
            parts = urlsplit(url)
            trusted = (
                parts.scheme == "wss"
                and _SARVAM_HOST.fullmatch(parts.hostname or "")
                and parts.port in (None, 443)
            )
        except (ValidationError, ValueError):
            raise ExternalFailure("sarvam_bad_reply") from None
        if not trusted:
            raise ExternalFailure("sarvam_untrusted_url")
        return url

    async def download_recording(self, interaction_id: str, file: IO[bytes]) -> None:
        account = self._account
        agent = f"{account.org_id}/{account.workspace_id}/{account.agent_id}"
        url = f"{_API}/analytics/v1/{agent}/recordings/{interaction_id}"
        with external_errors():
            try:
                async with self._http.stream("GET", url) as reply:
                    async for chunk in reply.aiter_bytes():
                        if file.tell() + len(chunk) > MAX_RECORDING_BYTES:
                            raise ExternalFailure("recording_too_large")
                        file.write(chunk)
            except httpx.HTTPStatusError as error:
                if error.response.status_code == httpx.codes.NOT_FOUND:
                    raise TryAgainLater("recording_not_ready") from None
                raise

    async def interactions(self, start: datetime, end: datetime) -> list[Interaction]:
        """Newest first, and at most 1,000."""
        return await self._listed("interactions", Interaction, start, end)

    async def attempts(self, start: datetime, end: datetime) -> list[Attempt]:
        """Every dialling in that time, answered or not. Newest first, and at most 1,000."""
        return await self._listed("attempts", Attempt, start, end)

    async def place_call(self, line: OutboundLine, call: PhoneCall) -> str:
        """Rings one person, once. Returns Sarvam's ID for the attempt.

        Any other failure than `UnclearResult` means that nobody was called.
        """
        account = self._account
        workspace = f"orgs/{account.org_id}/workspaces/{account.workspace_id}"
        request = {
            "app_config": {
                "app_id": account.agent_id,
                "app_version": account.agent_version,
                "connection_config": {
                    "connection_id": line.connection_id,
                    "agent_phone_number": line.phone_number,
                },
                "agent_variables": dict(call.variables),
                "app_overrides": {
                    "initial_bot_message": call.first_words,
                    "initial_language_name": call.language,
                },
            },
            "user_config": {"user_phone_number": call.to},
            "webhook_config": {"url": call.webhook_url, "metadata": dict(call.webhook_metadata)},
        }
        try:
            with external_errors():
                try:
                    reply = await self._http.post(
                        f"{_API}/outbounds/v1/{workspace}/outbounds", json=request
                    )
                except httpx.HTTPStatusError as error:
                    _log_refusal(error.response)
                    raise
        except ExternalFailure as failure:
            raise _dialling_failure(failure) from None
        try:
            return _Accepted.model_validate_json(reply.content).attempt_id
        except ValidationError:
            raise UnclearResult("sarvam_bad_reply") from None

    async def _listed[Item: BaseModel](
        self, what: str, item: type[Item], start: datetime, end: datetime
    ) -> list[Item]:
        account = self._account
        agent = f"{account.org_id}/{account.workspace_id}/{account.agent_id}"
        # An attempt nobody answered has no start.
        sort_by = "attempted_at" if what == "attempts" else "start_datetime"
        listed: list[Item] = []
        for page in range(_MAX_PAGES):
            with external_errors():
                reply = await self._http.get(
                    f"{_API}/analytics/v1/{agent}/{what}",
                    params={
                        "start_datetime": start.isoformat(),
                        "end_datetime": end.isoformat(),
                        "sort_by": sort_by,
                        "sort_order": "desc",
                        "limit": _PAGE,
                        "offset": page * _PAGE,
                        **({"include_forwarded_calls": "true"} if what == "interactions" else {}),
                    },
                )
            try:
                items = _Listed.model_validate_json(reply.content).items
            except ValidationError:
                raise ExternalFailure("sarvam_bad_reply") from None
            listed.extend(_readable(item, items))
            if len(items) < _PAGE:
                return listed
        log_event("sarvam.list_cut", what=what, count=len(listed))
        return listed


def _log_refusal(response: httpx.Response) -> None:
    """Which part of the request Sarvam names. Its text may quote a phone number (SECURITY D3), so
    only words from our own list are kept."""
    try:
        said = response.text.lower()
    except httpx.StreamError:  # The connection broke before all of it arrived.
        said = ""
    log_event(
        "sarvam.call_refused",
        status=response.status_code,
        about=",".join(dict.fromkeys(_REFUSAL_WORDS.findall(said))) or "nothing_known",
    )


def _dialling_failure(failure: ExternalFailure) -> ExternalFailure:
    """Only a 4xx says for certain that no phone rang."""
    refused = re.fullmatch(r"sarvam_4\d\d", failure.code) and failure.code != "sarvam_408"
    if isinstance(failure, OutOfCredits) or refused:
        return failure
    return UnclearResult(failure.code)


def _readable[Item: BaseModel](kind: type[Item], items: list[dict[str, object]]) -> Iterator[Item]:
    """One odd item must not hide the rest."""
    for item in items:
        try:
            yield kind.model_validate(item)
        except ValidationError:
            log_event("sarvam.item_unreadable", kind=kind.__name__)

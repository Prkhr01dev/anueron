"""Sarvam Voice Agents (`apps.sarvam.ai`): live calls and their recordings."""

import re
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import IO, Annotated
from urllib.parse import urlencode, urlsplit
from uuid import UUID

import httpx
from pydantic import AfterValidator, BaseModel, Field, ValidationError
from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import InvalidHandshake

from app.core.config import SarvamAccount
from app.core.external import ExternalFailure, TryAgainLater
from app.core.logging import log_event
from app.sarvam.http import external_errors, http_client

SAMPLE_RATE = 16_000
MAX_RECORDING_BYTES = 50_000_000
_API = "https://apps.sarvam.ai/api"
_MAX_MESSAGE_BYTES = 1_000_000
_SARVAM_HOST = re.compile(r"(?:[a-z0-9-]+\.)*sarvam\.ai")

_PAGE, _MAX_PAGES = 100, 10

Connect = Callable[[str], Awaitable[ClientConnection]]


# It becomes part of a URL, so its form is checked: a date, then an ID that may hold a time.
InteractionId = Annotated[str, Field(pattern=r"^[0-9]{8}/[A-Za-z0-9_:-]{1,100}$")]
# The interactions list leaves out the offset of its UTC times. Webhooks send it.
SarvamTime = Annotated[
    datetime, AfterValidator(lambda time: time if time.tzinfo else time.replace(tzinfo=UTC))
]


class _SignedUrl(BaseModel):
    url: str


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


class _Interactions(BaseModel):
    items: list[dict[str, object]]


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
        self._http = http_client(transport, **{"X-API-Key": key})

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
        account = self._account
        agent = f"{account.org_id}/{account.workspace_id}/{account.agent_id}"
        listed: list[Interaction] = []
        for page in range(_MAX_PAGES):
            with external_errors():
                reply = await self._http.get(
                    f"{_API}/analytics/v1/{agent}/interactions",
                    params={
                        "start_datetime": start.isoformat(),
                        "end_datetime": end.isoformat(),
                        "sort_by": "start_datetime",
                        "sort_order": "desc",
                        "limit": _PAGE,
                        "offset": page * _PAGE,
                    },
                )
            try:
                items = _Interactions.model_validate_json(reply.content).items
            except ValidationError:
                raise ExternalFailure("sarvam_bad_reply") from None
            listed.extend(_readable(items))
            if len(items) < _PAGE:
                return listed
        log_event("sarvam.interactions_cut", count=len(listed))
        return listed


def _readable(items: list[dict[str, object]]) -> Iterator[Interaction]:
    """One odd item must not hide the rest."""
    for item in items:
        try:
            yield Interaction.model_validate(item)
        except ValidationError:
            log_event("sarvam.interaction_unreadable")

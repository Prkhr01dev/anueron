"""Sarvam Voice Agents (`apps.sarvam.ai`): live calls and their recordings."""

import re
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import IO
from urllib.parse import urlencode, urlsplit
from uuid import UUID

import httpx
from pydantic import BaseModel, ValidationError
from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import InvalidHandshake

from app.core.config import SarvamAccount
from app.core.external import ExternalFailure, TryAgainLater
from app.sarvam.http import external_errors, http_client

SAMPLE_RATE = 16_000
MAX_RECORDING_BYTES = 50_000_000
_API = "https://apps.sarvam.ai/api"
_MAX_MESSAGE_BYTES = 1_000_000
_SARVAM_HOST = re.compile(r"(?:[a-z0-9-]+\.)*sarvam\.ai")

Connect = Callable[[str], Awaitable[ClientConnection]]


class _SignedUrl(BaseModel):
    url: str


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

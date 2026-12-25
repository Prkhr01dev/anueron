"""The WhatsApp Cloud API. The only code that contacts Meta."""

from collections.abc import Sequence

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.core.config import WhatsAppAccount
from app.core.external import ExternalFailure, TryAgainLater

_API = "https://graph.facebook.com/v27.0"
_TIMEOUT = httpx.Timeout(20, connect=10)
# Meta's rate limits: for the app, the account, the number, and one recipient.
_TEMPORARY_CODES = frozenset({4, 80007, 130429, 131056})


class UnclearResult(ExternalFailure):
    """The message may have been sent, so it must never be sent again."""


class _Message(BaseModel):
    id: str = Field(min_length=1)


class _Accepted(BaseModel):
    messages: list[_Message] = Field(min_length=1, max_length=1)


class _Error(BaseModel):
    code: int = Field(ge=0)


class _Refused(BaseModel):
    error: _Error


class WhatsApp:
    def __init__(
        self, account: WhatsAppAccount, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self._url = f"{_API}/{account.phone_number_id}/messages"
        token = account.access_token.get_secret_value()
        self._http = httpx.AsyncClient(
            transport=transport, timeout=_TIMEOUT, headers={"Authorization": f"Bearer {token}"}
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def send_template(
        self, to: str, template: str, language_code: str, parameters: Sequence[str]
    ) -> str:
        """Returns WhatsApp's ID for the message. `from None`: the errors hold the whole request."""
        body = [{"type": "text", "text": text} for text in parameters]
        message = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "template",
            "template": {
                "name": template,
                "language": {"code": language_code},
                "components": [{"type": "body", "parameters": body}],
            },
        }
        try:
            reply = await self._http.post(self._url, json=message)
        except httpx.TimeoutException:
            raise UnclearResult("whatsapp_timeout") from None
        except httpx.HTTPError:
            raise UnclearResult("whatsapp_no_answer") from None
        if not reply.is_success:
            raise _refusal(reply)
        try:
            return _Accepted.model_validate_json(reply.content).messages[0].id
        except ValidationError:
            raise UnclearResult("whatsapp_bad_reply") from None


def _refusal(reply: httpx.Response) -> ExternalFailure:
    """Only a 4xx says for certain that nothing was sent."""
    status = reply.status_code
    if not reply.is_client_error or status == httpx.codes.REQUEST_TIMEOUT:
        return UnclearResult(f"whatsapp_http_{status}")
    try:
        error = _Refused.model_validate_json(reply.content).error.code
    except ValidationError:
        error = None
    code = f"whatsapp_http_{status}" if error is None else f"whatsapp_{error}"[:64]
    if status == httpx.codes.TOO_MANY_REQUESTS or error in _TEMPORARY_CODES:
        seconds = reply.headers.get("Retry-After", "")
        return TryAgainLater(code, float(seconds) if seconds.isdecimal() else 0)
    return ExternalFailure(code)

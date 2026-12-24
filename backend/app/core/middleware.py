import logging
import traceback
from http import HTTPStatus
from pathlib import Path
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import Forbidden, error_response
from app.core.logging import log_event, request_id

APP_ROOT = str(Path(__file__).parents[1])
MAX_BODY_BYTES = 1_000_000
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
    "Referrer-Policy": "same-origin",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Content-Type-Options": "nosniff",
}


class RequestGuard:
    """Applies to every HTTP request, including ones that fail before reaching a route."""

    def __init__(self, app: ASGIApp, origin: str) -> None:
        self.app = app
        self.origin = origin

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id.set(uuid4().hex)
        status = 0

        async def guarded_send(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers.update({**SECURITY_HEADERS, "X-Request-ID": request_id.get()})
            await send(message)

        try:
            if self._is_forged(scope):
                refusal = error_response(
                    Forbidden.status, Forbidden.code, "This request came from another site."
                )
                await refusal(scope, receive, guarded_send)
            else:
                await self.app(scope, _capped(receive), guarded_send)
        except Exception as error:  # noqa: BLE001 - last resort: log it safely, answer 500
            _log_unexpected(error)
            if status:
                raise RuntimeError("Response failed after it started") from None
            failure = error_response(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                "internal_error",
                "Something went wrong. Try again, and quote the request ID if it continues.",
            )
            await failure(scope, receive, guarded_send)
        route = getattr(scope.get("route"), "path", "unmatched")
        log_event("http.request", method=scope["method"], route=route, status=status)

    def _is_forged(self, scope: Scope) -> bool:
        """Browsers always send Origin on these requests. Only a cookieless client may omit it."""
        if scope["method"] in SAFE_METHODS:
            return False
        headers = Headers(scope=scope)
        origin = headers.get("origin")
        return origin != self.origin and (origin is not None or "cookie" in headers)


def _capped(receive: Receive) -> Receive:
    """FastAPI's `max_body_size` also counts chunks, but answers in plain text, not our shape."""
    received = 0

    async def capped_receive() -> Message:
        nonlocal received
        message = await receive()
        received += len(message.get("body", b""))
        if received > MAX_BODY_BYTES:
            raise HTTPException(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
        return message

    return capped_receive


def _log_unexpected(error: Exception) -> None:
    # The error text may hold query values or personal data, so log only its type and place.
    frames = traceback.extract_tb(error.__traceback__)
    ours = [frame for frame in frames if frame.filename.startswith(APP_ROOT)][-1]
    where = f"{ours.filename.removeprefix(APP_ROOT)}:{ours.lineno}"
    log_event("http.failed", level=logging.ERROR, error=type(error).__name__, at=where)

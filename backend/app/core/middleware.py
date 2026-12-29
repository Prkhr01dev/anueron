from collections.abc import Mapping
from http import HTTPStatus
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import Forbidden, error_response
from app.core.logging import log_event, log_failure, request_id

MAX_BODY_BYTES = 1_000_000
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
CSP = "Content-Security-Policy"
SECURITY_HEADERS = {
    CSP: ("default-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"),
    "Referrer-Policy": "same-origin",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Content-Type-Options": "nosniff",
}


class RequestGuard:
    """Applies to every request and WebSocket, including ones that fail before reaching a route."""

    def __init__(
        self,
        app: ASGIApp,
        origin: str,
        websocket_origin: str,
        body_limits: Mapping[str, int] | None = None,
    ) -> None:
        """`body_limits` is in bytes, for the few paths that take more than the usual body."""
        self.headers = SECURITY_HEADERS
        if websocket_origin != origin.replace("http", "ws", 1):
            policy = f"{SECURITY_HEADERS[CSP]}; connect-src 'self' {websocket_origin}"
            self.headers = {**SECURITY_HEADERS, CSP: policy}
        self.app = app
        self.origin = origin
        self.body_limits = body_limits or {}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await self.app(scope, receive, send)
            return
        request_id.set(uuid4().hex)
        if scope["type"] == "websocket":
            await self._guard_websocket(scope, receive, send)
        else:
            await self._guard_http(scope, receive, send)

    async def _guard_websocket(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Browsers open these from any site and send cookies, so Origin is always required."""
        if Headers(scope=scope).get("origin") != self.origin:
            await _another_site()(scope, receive, send)
            return
        try:
            await self.app(scope, receive, send)
        except Exception as error:  # noqa: BLE001 - the server would log its text and stack
            log_failure("websocket.failed", error)

    async def _guard_http(self, scope: Scope, receive: Receive, send: Send) -> None:
        status = 0

        async def guarded_send(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers.update({**self.headers, "X-Request-ID": request_id.get()})
                if scope["path"].startswith("/api/"):
                    # One person's answer must never be kept for the next, here or on the way.
                    headers.setdefault("Cache-Control", "no-store")
            await send(message)

        try:
            if self._is_forged(scope):
                await _another_site()(scope, receive, guarded_send)
            else:
                limit = self.body_limits.get(scope["path"], MAX_BODY_BYTES)
                await self.app(scope, _capped(receive, limit), guarded_send)
        except Exception as error:  # noqa: BLE001 - last resort: log it safely, answer 500
            log_failure("http.failed", error)
            if status:
                raise RuntimeError("Response failed after it started") from None
            failure = error_response(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                "internal_error",
                "Something went wrong on our server. Try again. If it continues, give the request"
                " ID to whoever runs this service.",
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


def _another_site() -> Response:
    message = "This request came from another site."
    return error_response(Forbidden.status, Forbidden.code, message)


def _capped(receive: Receive, limit: int) -> Receive:
    """FastAPI's `max_body_size` also counts chunks, but answers in plain text, not our shape."""
    received = 0

    async def capped_receive() -> Message:
        nonlocal received
        message = await receive()
        received += len(message.get("body", b""))
        if received > limit:
            raise HTTPException(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
        return message

    return capped_receive

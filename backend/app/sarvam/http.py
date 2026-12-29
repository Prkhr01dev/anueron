"""What both Sarvam clients share: HTTPS only, timeouts, and one mapping of failures."""

from collections.abc import Iterator, Mapping
from contextlib import contextmanager, suppress

import httpx

from app.core.external import ExternalFailure, OutOfCredits, TryAgainLater

_TIMEOUT = httpx.Timeout(30, connect=10)
_WORTH_RETRYING = frozenset({429, 500, 502, 503})


def http_client(
    transport: httpx.AsyncBaseTransport | None,
    headers: Mapping[str, str] | None = None,
    *,
    keep_open: float = 5,
) -> httpx.AsyncClient:
    """`keep_open` is how many seconds an idle connection waits for the next request."""
    return httpx.AsyncClient(
        transport=transport,
        headers=headers,
        timeout=_TIMEOUT,
        limits=httpx.Limits(
            max_connections=100, max_keepalive_connections=20, keepalive_expiry=keep_open
        ),
        event_hooks={"request": [_require_https], "response": [_refuse_errors]},
    )


async def _require_https(request: httpx.Request) -> None:
    if request.url.scheme != "https":
        raise ExternalFailure("sarvam_insecure_url")


async def _refuse_errors(response: httpx.Response) -> None:
    """Raises before the SDK sees an error, because it would retry ones we must not."""
    if response.is_error:
        # Raising closes the answer, so its text must be read first.
        with suppress(httpx.HTTPError):
            await response.aread()
    response.raise_for_status()


@contextmanager
def external_errors() -> Iterator[None]:
    """`from None` throughout: the original errors quote whole URLs, some of them signed."""
    try:
        yield
    except httpx.HTTPStatusError as error:
        raise _failure(error.response) from None
    except (httpx.TimeoutException, TimeoutError):
        raise TryAgainLater("sarvam_timeout") from None
    except httpx.TransportError:
        raise TryAgainLater("sarvam_unreachable") from None


def _failure(response: httpx.Response) -> ExternalFailure:
    code = f"sarvam_{response.status_code}"
    if response.status_code == httpx.codes.PAYMENT_REQUIRED:
        return OutOfCredits(code)
    if response.status_code in _WORTH_RETRYING:
        seconds = response.headers.get("Retry-After", "")
        return TryAgainLater(code, float(seconds) if seconds.isdecimal() else 0)
    return ExternalFailure(code)

from typing import Annotated

from fastapi import Depends, Request

from app.core.rate_limit import RateLimiter


class Limits:
    """Every limit in one place."""

    def __init__(self) -> None:
        self.login_by_ip = RateLimiter(5, 15 * 60)
        # Far above the per-address limit, so one stranger cannot lock an account's owner out.
        self.login_by_email = RateLimiter(50, 15 * 60)
        # Separate, so failed logins elsewhere never stop a signed-in person changing it.
        self.password_change_by_email = RateLimiter(10, 15 * 60)
        self.sign_up_by_ip = RateLimiter(10, 15 * 60)
        self.lookup_by_ip = RateLimiter(120, 60)
        # Separate, so product lookups never leave a new call without its opening.
        self.call_start_by_ip = RateLimiter(120, 60)


def limits(request: Request) -> Limits:
    configured: Limits = request.app.state.limits
    return configured


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


LimitsDep = Annotated[Limits, Depends(limits)]
ClientIp = Annotated[str, Depends(client_ip)]

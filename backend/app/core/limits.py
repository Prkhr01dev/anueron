from ipaddress import IPv6Address, ip_address, ip_network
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
        self.password_reset_by_ip = RateLimiter(10, 15 * 60)
        # Reading a file takes a process, and sometimes a paid question to a model.
        self.file_by_user = RateLimiter(30, 5 * 60)
        # Each search is a paid request.
        self.quote_search_by_user = RateLimiter(30, 60)
        self.demo_visit_by_ip = RateLimiter(10, 60)
        self.demo_by_ip = RateLimiter(120, 60)
        self.demo_clip_by_ip = RateLimiter(30, 60)
        # Each may spend up to the cap for one business, so few are allowed.
        self.new_business_by_ip = RateLimiter(3, 24 * 60 * 60)
        self.lookup_by_ip = RateLimiter(120, 60)
        # Separate, so product lookups never leave a new call without its opening.
        self.call_start_by_ip = RateLimiter(120, 60)
        # Every message costs money and holds one of Sarvam's 60 requests per minute.
        self.assistant_by_user = RateLimiter(30, 15 * 60)


def limits(request: Request) -> Limits:
    configured: Limits = request.app.state.limits
    return configured


def client_ip(request: Request) -> str:
    """One customer usually holds a whole /64 of IPv6 addresses, so those count as one."""
    host = request.client.host if request.client else "unknown"
    try:
        address = ip_address(host)
    except ValueError:
        return host
    if isinstance(address, IPv6Address):
        return str(address.ipv4_mapped or ip_network((address.packed, 64), strict=False))
    return host


LimitsDep = Annotated[Limits, Depends(limits)]
ClientIp = Annotated[str, Depends(client_ip)]

import pytest

from app.core.errors import RateLimited
from app.core.rate_limit import RateLimiter


def test_window_slides_and_callers_are_separate() -> None:
    now = 0.0
    limiter = RateLimiter(limit=2, window_seconds=10, clock=lambda: now)
    limiter.hit("a")
    now = 6
    limiter.hit("a")
    with pytest.raises(RateLimited):
        limiter.hit("a")
    limiter.hit("b")
    now = 11
    limiter.hit("a")
    with pytest.raises(RateLimited):
        limiter.hit("a")

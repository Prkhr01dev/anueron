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


@pytest.mark.parametrize(
    ("window", "waited", "said"),
    [
        (60, 0, "in 1 minute."),
        (15 * 60, 0, "in 15 minutes."),
        (15 * 60, 14 * 60 - 1, "in 2 minutes."),
        (24 * 60 * 60, 1, "in 24 hours."),
    ],
)
def test_a_refusal_says_how_long_to_wait(window: float, waited: float, said: str) -> None:
    now = 0.0
    limiter = RateLimiter(limit=1, window_seconds=window, clock=lambda: now)
    limiter.hit("a")
    now = waited
    with pytest.raises(RateLimited) as refused:
        limiter.hit("a")
    assert str(refused.value).endswith(said)

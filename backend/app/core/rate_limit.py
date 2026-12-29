import time
from collections.abc import Callable
from math import ceil

from app.core.errors import RateLimited


class RateLimiter:
    """Sliding window in memory, which is enough while the API is one process."""

    def __init__(
        self, limit: int, window_seconds: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._limit = limit
        self._window_seconds = window_seconds
        self._clock = clock
        self._hits: dict[str, list[float]] = {}

    def hit(self, key: str) -> None:
        now = self._clock()
        self._forget_before(now - self._window_seconds)
        recent = [at for at in self._hits.get(key, []) if at > now - self._window_seconds]
        if len(recent) >= self._limit:
            wait = _in_words(recent[0] + self._window_seconds - now)
            raise RateLimited(
                f"Too many attempts, so this one was not carried out. Try again in {wait}."
            )
        # Re-inserting keeps keys ordered by last hit, so forgetting stops at the first recent one.
        self._hits.pop(key, None)
        self._hits[key] = [*recent, now]

    def _forget_before(self, cutoff: float) -> None:
        while self._hits and self._hits[oldest := next(iter(self._hits))][-1] <= cutoff:
            del self._hits[oldest]


def _in_words(seconds: float) -> str:
    """Rounded up, so nobody is told to come back too early."""
    minutes = ceil(seconds / 60)
    count, unit = (ceil(minutes / 60), "hour") if minutes > 90 else (minutes, "minute")
    return f"{count} {unit}" if count == 1 else f"{count} {unit}s"

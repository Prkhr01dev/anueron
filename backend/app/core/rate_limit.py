import time
from collections.abc import Callable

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
            raise RateLimited("Too many attempts. Wait a few minutes and try again.")
        # Re-inserting keeps keys ordered by last hit, so forgetting stops at the first recent one.
        self._hits.pop(key, None)
        self._hits[key] = [*recent, now]

    def _forget_before(self, cutoff: float) -> None:
        while self._hits and self._hits[oldest := next(iter(self._hits))][-1] <= cutoff:
            del self._hits[oldest]

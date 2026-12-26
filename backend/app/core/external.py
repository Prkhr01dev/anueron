"""How a call to an outside service can fail. Background jobs decide what to do from the type."""

from datetime import datetime


class ExternalFailure(Exception):
    """Trying again will not help. The code is ours and is safe to log, store and show."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class TryAgainLater(ExternalFailure):
    def __init__(self, code: str, retry_after: float = 0) -> None:
        super().__init__(code)
        self.retry_after = retry_after
        """Seconds the service asked us to wait."""


class UnclearResult(ExternalFailure):
    """The service may have done it, so it must never be asked again."""


class NotYet(ExternalFailure):
    """Raised before anything was asked of a service: a rule says to wait until then."""

    def __init__(self, code: str, until: datetime) -> None:
        super().__init__(code)
        self.until = until


class OutOfCredits(ExternalFailure):
    """Every paid request will fail until a person adds credits."""

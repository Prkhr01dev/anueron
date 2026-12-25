"""How a call to an outside service can fail. Background jobs decide what to do from the type."""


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


class OutOfCredits(ExternalFailure):
    """Every paid request will fail until a person adds credits."""

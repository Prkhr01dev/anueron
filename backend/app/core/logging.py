import logging
from contextvars import ContextVar

request_id: ContextVar[str] = ContextVar("request_id", default="-")

_logger = logging.getLogger("anueron")


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def log_event(event: str, *, level: int = logging.INFO, **fields: object) -> None:
    """Pass IDs, counts and states only: never names, emails, phone numbers or free text."""
    details = "".join(f" {name}={value}" for name, value in fields.items())
    _logger.log(level, "%s request_id=%s%s", event, request_id.get(), details)

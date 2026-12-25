import logging
import traceback
from contextvars import ContextVar
from pathlib import Path

APP_ROOT = str(Path(__file__).parents[1])

request_id: ContextVar[str] = ContextVar("request_id", default="-")

_logger = logging.getLogger("anueron")


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # Both log whole URLs, and ours hold call tickets or Sarvam's signatures.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.error").addFilter(_has_no_url)


def _has_no_url(record: logging.LogRecord) -> bool:
    return not str(record.msg).startswith('%s - "WebSocket')


def log_event(event: str, *, level: int = logging.INFO, **fields: object) -> None:
    """Pass IDs, counts and states only: never names, emails, phone numbers or free text."""
    details = "".join(f" {name}={value}" for name, value in fields.items())
    _logger.log(level, "%s request_id=%s%s", event, request_id.get(), details)


def log_failure(event: str, error: Exception, **ids: object) -> None:
    """The error text may hold query values or personal data, so log only its type and place."""
    frames = traceback.extract_tb(error.__traceback__)
    ours = [frame for frame in frames if frame.filename.startswith(APP_ROOT)][-1]
    where = f"{ours.filename.removeprefix(APP_ROOT)}:{ours.lineno}"
    log_event(event, level=logging.ERROR, error=type(error).__name__, at=where, **ids)

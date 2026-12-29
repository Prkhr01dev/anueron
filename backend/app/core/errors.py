import re
from collections.abc import Iterable, Mapping
from http import HTTPStatus
from typing import Any, ClassVar

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.logging import request_id


class DomainError(Exception):
    """A failure the caller can act on. The message is shown to them, so it never quotes input."""

    status: ClassVar[HTTPStatus]
    code: ClassVar[str]


class InvalidInput(DomainError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_input"


class Unauthenticated(DomainError):
    status = HTTPStatus.UNAUTHORIZED
    code = "unauthenticated"


class Forbidden(DomainError):
    status = HTTPStatus.FORBIDDEN
    code = "forbidden"


class NotFound(DomainError):
    status = HTTPStatus.NOT_FOUND
    code = "not_found"


class Conflict(DomainError):
    status = HTTPStatus.CONFLICT
    code = "conflict"


class StaleVersion(Conflict):
    code = "stale_version"

    def __init__(self) -> None:
        super().__init__("This changed since you opened it. Reload it and try again.")


class RateLimited(DomainError):
    status = HTTPStatus.TOO_MANY_REQUESTS
    code = "rate_limited"


class Unavailable(DomainError):
    """A service we depend on cannot help now. Nothing was saved. The rest still works."""

    status = HTTPStatus.SERVICE_UNAVAILABLE
    code = "unavailable"


def found[T](item: T | None, what: str) -> T:
    if item is None:
        raise NotFound(f"{what} not found.")
    return item


def error_response(
    status: int, code: str, message: str, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    body = {"code": code, "message": message, "request_id": request_id.get()}
    return JSONResponse({"error": body}, status_code=status, headers=headers)


def describe_validation(errors: Iterable[Mapping[str, Any]]) -> str:
    """Say where and why, without repeating the value or an unknown field's name."""
    return "; ".join(_describe(error) for error in errors)


# Where a value came from in the request says nothing to the person who gave it.
_SOURCES = {"body", "query", "path"}


def _describe(error: Mapping[str, Any]) -> str:
    location = [str(part) for part in error["loc"]]
    if location and location[0] in _SOURCES:
        location = location[1:]
    if error["type"] == "extra_forbidden":
        location = location[:-1]
    reason = _reason(error)
    return f"{'.'.join(location)}: {reason}" if location else reason


_WHOLE, _NUMBER, _YES_NO = "must be a whole number", "must be a number", "must be yes or no"
_REASONS = {
    "extra_forbidden": "contains an unknown field",
    "missing": "is required",
    "string_pattern_mismatch": "has an invalid format",
    "uuid_parsing": "must be a valid ID",
    "int_parsing": _WHOLE,
    "int_type": _WHOLE,
    "int_from_float": _WHOLE,
    "float_parsing": _NUMBER,
    "float_type": _NUMBER,
    "finite_number": _NUMBER,
    "bool_parsing": _YES_NO,
    "bool_type": _YES_NO,
}


def _reason(error: Mapping[str, Any]) -> str:
    """In plain words: people read these beside their own form or file."""
    if reason := _REASONS.get(error["type"]):
        return reason
    limits = error.get("ctx", {})
    match error["type"]:
        case "union_tag_invalid":
            allowed = re.findall(r"'(\w+)'", limits["expected_tags"])
            return f"type must be one of {', '.join(allowed)}"
        case "string_too_long" | "too_long":
            return f"must have at most {_size(limits['max_length'], error['input'])}"
        case "string_too_short" | "too_short" if limits["min_length"] == 1:
            return "must not be empty"
        case "string_too_short" | "too_short":
            return f"must have at least {_size(limits['min_length'], error['input'])}"
        case "greater_than_equal":
            return f"must be at least {limits['ge']}"
        case "less_than_equal":
            return f"must be at most {limits['le']}"
    message: str = error["msg"].removeprefix("Value error, ")
    return re.sub(r"^\w+ should\b", "must", message)


def _size(limit: int, given: object) -> str:
    """A list has entries. Everything else with a length is text, a hidden password too."""
    unit = "entries" if isinstance(given, (list, tuple, dict)) else "characters"
    return f"{limit} {unit}"


# What the framework refuses by itself, where a person can cause it.
_HTTP_REASONS = {
    HTTPStatus.REQUEST_ENTITY_TOO_LARGE: (
        "This is too large to send, so nothing was saved. Choose a smaller file, or split it."
    ),
    HTTPStatus.UNSUPPORTED_MEDIA_TYPE: (
        "This kind of file cannot be read here, so nothing was saved. Choose a CSV file."
    ),
}


async def _on_error(_: Request, error: Exception) -> JSONResponse:
    match error:
        case DomainError():
            return error_response(error.status, error.code, str(error))
        case RequestValidationError():
            message = describe_validation(error.errors())
            return error_response(InvalidInput.status, InvalidInput.code, message)
        case HTTPException():
            status = HTTPStatus(error.status_code)
            message = _HTTP_REASONS.get(status, status.phrase)
            return error_response(status, status.name.lower(), message, error.headers)
    raise error


def install_error_handlers(app: FastAPI) -> None:
    for error_type in (DomainError, RequestValidationError, HTTPException):
        app.add_exception_handler(error_type, _on_error)

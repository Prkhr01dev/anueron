import re
from collections.abc import Iterable, Mapping
from http import HTTPStatus
from typing import Any, ClassVar, Self

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.external import ExternalFailure, OutOfCredits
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

    @classmethod
    def because(cls, failure: ExternalFailure) -> Self:
        if isinstance(failure, OutOfCredits):
            return cls(
                "The spending limit is reached, so this is paused. Everything else keeps working."
            )
        return cls("This is not available right now. Try again in a minute.")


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


def _describe(error: Mapping[str, Any]) -> str:
    location = [str(part) for part in error["loc"] if part != "body"]
    match error["type"]:
        case "extra_forbidden":
            location, reason = location[:-1], "contains an unknown field"
        case "union_tag_invalid":
            allowed = re.findall(r"'(\w+)'", error["ctx"]["expected_tags"])
            reason = f"type must be one of {', '.join(allowed)}"
        case "string_pattern_mismatch":
            reason = "has an invalid format"
        case "uuid_parsing":
            reason = "must be a valid ID"
        case _:
            reason = error["msg"].removeprefix("Value error, ")
    return f"{'.'.join(location) or 'request'}: {reason}"


async def _on_error(_: Request, error: Exception) -> JSONResponse:
    match error:
        case DomainError():
            return error_response(error.status, error.code, str(error))
        case RequestValidationError():
            message = describe_validation(error.errors())
            return error_response(InvalidInput.status, InvalidInput.code, message)
        case HTTPException():
            status = HTTPStatus(error.status_code)
            return error_response(status, status.name.lower(), status.phrase, error.headers)
    raise error


def install_error_handlers(app: FastAPI) -> None:
    for error_type in (DomainError, RequestValidationError, HTTPException):
        app.add_exception_handler(error_type, _on_error)

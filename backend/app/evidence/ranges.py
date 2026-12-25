"""One byte range of a small response held in memory (RFC 9110, section 14).

Safari plays audio only when it can ask for parts. Starlette does this for files alone, and
writing a clip to disk would leave copies of someone's voice behind.
"""

import re

from fastapi import Request, Response, status

_RANGE = re.compile(r"bytes\s*=\s*(\d{0,18})-(\d{0,18})", re.ASCII | re.IGNORECASE)


def ranged(request: Request, content: bytes, media_type: str, headers: dict[str, str]) -> Response:
    """Everything, if no range is asked for or it cannot be read, as the standard allows."""
    size = len(content)
    headers = headers | {"Accept-Ranges": "bytes"}
    asked = _asked(request, size)
    if asked is None:
        return Response(content, media_type=media_type, headers=headers)
    if not asked:
        headers["Content-Range"] = f"bytes */{size}"
        return Response(status_code=status.HTTP_416_RANGE_NOT_SATISFIABLE, headers=headers)
    headers["Content-Range"] = f"bytes {asked.start}-{asked.stop - 1}/{size}"
    part = content[asked.start : asked.stop]
    return Response(part, status.HTTP_206_PARTIAL_CONTENT, headers, media_type)


def _asked(request: Request, size: int) -> range | None:
    """Empty when nothing of the content was asked for."""
    # We send no ETag, so an `If-Range` can only be about something else.
    if "if-range" in request.headers:
        return None
    found = _RANGE.fullmatch(request.headers.get("range", "").strip())
    first, last = found.groups() if found else ("", "")
    if first:
        if last and int(last) < int(first):
            return None
        return range(int(first), min(int(last) + 1, size) if last else size)
    return range(max(0, size - int(last)), size) if last else None

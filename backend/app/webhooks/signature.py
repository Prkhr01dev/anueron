"""Proof that a delivery came from Sarvam (SECURITY W4)."""

import hashlib
import hmac
import time
from typing import Annotated

from fastapi import Depends, Header, Request
from pydantic import SecretStr

from app.core.deps import SettingsDep
from app.core.errors import Unauthenticated
from app.identity.access import access_rule

MAX_AGE_SECONDS = 300


@access_rule
async def signed_by_sarvam(
    request: Request,
    settings: SettingsDep,
    sarvam_signature: Annotated[str, Header()] = "",
    sarvam_timestamp: Annotated[str, Header()] = "",
) -> bytes:
    """The raw body, which nothing may parse before this."""
    body = await request.body()
    secret = settings.sarvam_webhook_secret
    if (
        secret is None
        or not _is_recent(sarvam_timestamp)
        or not hmac.compare_digest(
            signature(secret, sarvam_timestamp, body).encode(), sarvam_signature.encode()
        )
    ):
        raise Unauthenticated("A valid Sarvam signature is required.")
    return body


SignedBody = Annotated[bytes, Depends(signed_by_sarvam)]


def signature(secret: SecretStr, timestamp: str, body: bytes) -> str:
    key = secret.get_secret_value().encode()
    return f"sha256={hmac.new(key, f'{timestamp}.'.encode() + body, hashlib.sha256).hexdigest()}"


def _is_recent(timestamp: str) -> bool:
    # The length also keeps `int` from working through a header full of digits.
    if not timestamp.isdecimal() or len(timestamp) > 12:
        return False
    return abs(time.time() - int(timestamp)) <= MAX_AGE_SECONDS

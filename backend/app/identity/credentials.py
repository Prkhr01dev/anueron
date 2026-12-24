"""Passwords and random tokens. Hashing is slow on purpose, so never await it in a transaction."""

import asyncio
import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from pydantic import SecretStr

from app.core.errors import InvalidInput

_hasher = PasswordHasher()
# Checked when the email is unknown, so both failures take the same time.
_UNKNOWN_USER_HASH = _hasher.hash(secrets.token_urlsafe())


async def hash_new_password(password: SecretStr, email: str) -> str:
    name = email.partition("@")[0]
    # A one or two letter name would rule out almost every password.
    if len(name) > 2 and name in password.get_secret_value().lower():
        raise InvalidInput("The password must not contain your email name.")
    return await asyncio.to_thread(_hasher.hash, password.get_secret_value())


async def password_matches(password_hash: str | None, password: SecretStr) -> bool:
    known = password_hash or _UNKNOWN_USER_HASH
    return await asyncio.to_thread(_verify, known, password.get_secret_value())


def new_token() -> str:
    return secrets.token_urlsafe(32)


def digest(token: str) -> bytes:
    """What is stored: a leaked database reveals no usable token."""
    return hashlib.sha256(token.encode(errors="surrogatepass")).digest()


def _verify(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False

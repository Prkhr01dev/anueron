"""The only place that handles a full phone number (SECURITY D1)."""

import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import Settings

_NONCE_BYTES = 12


@dataclass(frozen=True)
class SealedPhone:
    encrypted: bytes
    hash: bytes
    last4: str


def normalise_phone(text: str) -> str:
    """E.164. A number without a country code is taken to be an Indian mobile."""
    digits = re.sub(r"[ ()-]", "", text)
    if match := re.fullmatch(r"(?:\+?91|0)?([6-9][0-9]{9})", digits):
        return f"+91{match[1]}"
    if re.fullmatch(r"\+(?!91)[1-9][0-9]{7,14}", digits):
        return digits
    raise ValueError("must be a 10-digit Indian mobile number, or start with + and a country code")


def without_phone(text: str) -> str:
    """For free text beside a phone number: a number typed there would be saved unencrypted."""
    if re.search(r"(?:\d[ ().+/-]*){10}", text):
        raise ValueError("must not contain a phone number")
    return text


def seal_phone(number: str, settings: Settings) -> SealedPhone:
    """`number` is already normalised, so one person always gets the same hash."""
    plain = number.encode()
    hash_key = settings.phone_hash_key.get_secret_value()
    phone_hash = hmac.new(hash_key, plain, hashlib.sha256).digest()
    nonce = secrets.token_bytes(_NONCE_BYTES)
    # Binding the hash stops ciphertext from being moved to another contact's row.
    cipher = AESGCM(settings.phone_encryption_key.get_secret_value())
    return SealedPhone(nonce + cipher.encrypt(nonce, plain, phone_hash), phone_hash, number[-4:])


def open_phone(encrypted: bytes, phone_hash: bytes, settings: Settings) -> str:
    """Only for the moment of calling or messaging. Never store, log or return the result."""
    cipher = AESGCM(settings.phone_encryption_key.get_secret_value())
    nonce, ciphertext = encrypted[:_NONCE_BYTES], encrypted[_NONCE_BYTES:]
    return cipher.decrypt(nonce, ciphertext, phone_hash).decode()

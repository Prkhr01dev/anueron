from base64 import b64decode
from pathlib import Path
from typing import Annotated

from pydantic import (
    BeforeValidator,
    Field,
    SecretBytes,
    SecretStr,
    ValidationError,
    ValidationInfo,
    field_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


def _decode_key(value: object) -> bytes:
    """The input is never quoted: it is a secret, even when it is malformed."""
    try:
        key = b64decode(str(value), validate=True)
    except ValueError:
        key = b""
    if len(key) != 32:
        raise ValueError("must be 32 random bytes in base64")
    return key


Key256 = Annotated[SecretBytes, BeforeValidator(_decode_key)]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    database_url: SecretStr
    # The only origin allowed to change state, exactly as a browser sends it.
    app_origin: Annotated[str, Field(pattern=r"^https?://[^/\s]+$")]
    phone_encryption_key: Key256
    phone_hash_key: Key256
    # Without it, the voice agent's routes refuse every request.
    voice_tool_token: Annotated[SecretStr, Field(min_length=32)] | None = None

    @field_validator("phone_hash_key")
    @classmethod
    def _keys_are_separate(cls, value: SecretBytes, info: ValidationInfo) -> SecretBytes:
        if value == info.data.get("phone_encryption_key"):
            raise ValueError("must differ from PHONE_ENCRYPTION_KEY")
        return value


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as error:
        names = ", ".join(sorted({str(item["loc"][0]).upper() for item in error.errors()}))
        raise SystemExit(f"Missing or invalid settings: {names}. See .env.example.") from None

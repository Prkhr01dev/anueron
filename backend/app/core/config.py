from base64 import b64decode
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated
from uuid import UUID

from pydantic import (
    BeforeValidator,
    Field,
    NonNegativeInt,
    PositiveInt,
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
# These go into URL paths, so nothing that could change the path is accepted.
PathId = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")]


@dataclass(frozen=True)
class SarvamAccount:
    speech_key: SecretStr
    agents_key: SecretStr
    org_id: str
    workspace_id: str
    agent_id: str
    agent_version: int | None = None


@dataclass(frozen=True)
class OutboundLine:
    """The number our agent calls from, and Sarvam's connection to its telecom provider."""

    connection_id: str
    phone_number: str


@dataclass(frozen=True)
class WhatsAppAccount:
    access_token: SecretStr
    phone_number_id: str


@dataclass(frozen=True)
class SpendCaps:
    """In paise. The last two are None where nobody can sign up and no limit was set."""

    total: int
    daily: int | None = None
    business: int | None = None

    @property
    def for_one_business(self) -> int:
        """The most that a business can ever spend."""
        return self.total if self.business is None else min(self.business, self.total)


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
    # Where the browser opens a live call, if that is not the address above.
    call_origin: Annotated[str, Field(pattern=r"^https?://[^/\s]+$")] | None = None
    phone_encryption_key: Key256
    phone_hash_key: Key256
    # Without it, the voice agent's routes refuse every request.
    voice_tool_token: Annotated[SecretStr, Field(min_length=32)] | None = None

    sarvam_api_key: SecretStr | None = None
    sarvam_agents_api_key: SecretStr | None = None
    sarvam_org_id: PathId | None = None
    sarvam_workspace_id: PathId | None = None
    sarvam_agent_id: PathId | None = None
    # Without it, Sarvam picks the version, so a change in its dashboard could reach live calls.
    sarvam_agent_version: PositiveInt | None = None
    # The number we call from. Browser calls do not need it.
    sarvam_connection_id: PathId | None = None
    sarvam_phone_number: Annotated[str, Field(pattern=r"^\+[1-9][0-9]{7,14}$")] | None = None
    # Without it, Sarvam's webhooks are refused.
    sarvam_webhook_secret: SecretStr | None = None
    speech_model: str = "saaras:v4"
    # Fits our answer shapes far better than `sarvam-105b`, at the same price.
    chat_model: str = "sarvam-105b-conversations"
    decision_model: str = "sarvam-prism"
    # A change makes every call indexed so far unsearchable, because vectors would not compare.
    embedding_model: str = "embeddinggemma-2"
    # How sure Prism must be. Changed only on tuning calls, never on held-out ones.
    evidence_threshold: Annotated[float, Field(ge=0.5, le=1)] = 0.8

    whatsapp_access_token: SecretStr | None = None
    whatsapp_app_secret: SecretStr | None = None
    whatsapp_phone_number_id: PathId | None = None
    # Our own random text, typed into Meta's dashboard too. Without it, Meta cannot connect.
    whatsapp_verify_token: Annotated[SecretStr, Field(min_length=32)] | None = None

    messages_enabled: bool = False
    calls_enabled: bool = False
    # Someone has the telecom provider's written word that automated calls from it are declared.
    outbound_number_declared: bool = False
    # Without a cap set, nothing may be spent.
    spend_cap_paise: NonNegativeInt = 0
    # Deletes audio, transcripts and contacts 45 days after the event. Nothing brings them back.
    purge_enabled: bool = False
    # How many background jobs one worker process runs at once.
    worker_jobs: Annotated[int, Field(ge=1, le=16)] = 4
    # The one business whose shared calls visitors may see, and the key in the private link that
    # admits them. Without both there is no demo. A new key shuts out everyone who had the old one.
    demo_business_id: UUID | None = None
    demo_key: Annotated[SecretStr, Field(min_length=32)] | None = None
    daily_spend_cap_paise: NonNegativeInt | None = None
    business_spend_cap_paise: NonNegativeInt | None = None
    # Shown to whoever asks for a paid plan. Without it, the screens name no address.
    contact_email: Annotated[str, Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")] | None = None
    # Lets anyone open a business here, so it needs both caps above.
    sign_up_enabled: bool = False
    data_dir: Path = REPO_ROOT / "data"
    # Built by `npm run build`. During development Vite serves the screens instead.
    web_dir: Path = REPO_ROOT / "frontend" / "dist"
    # What was measured about the product itself. Read only, and the same for every business.
    eval_dir: Path = REPO_ROOT / "eval"

    @field_validator("phone_hash_key")
    @classmethod
    def _keys_are_separate(cls, value: SecretBytes, info: ValidationInfo) -> SecretBytes:
        if value == info.data.get("phone_encryption_key"):
            raise ValueError("must differ from PHONE_ENCRYPTION_KEY")
        return value

    @field_validator("sign_up_enabled")
    @classmethod
    def _strangers_have_caps(cls, value: bool, info: ValidationInfo) -> bool:
        caps = ("daily_spend_cap_paise", "business_spend_cap_paise")
        if value and any(info.data.get(cap) is None for cap in caps):
            raise ValueError("needs DAILY_SPEND_CAP_PAISE and BUSINESS_SPEND_CAP_PAISE")
        return value

    @property
    def websocket_origin(self) -> str:
        return (self.call_origin or self.app_origin).replace("http", "ws", 1)

    @property
    def spend_caps(self) -> SpendCaps:
        return SpendCaps(
            self.spend_cap_paise, self.daily_spend_cap_paise, self.business_spend_cap_paise
        )

    @property
    def sarvam(self) -> SarvamAccount | None:
        """Absent until all five are set. Everything except calls works without it."""
        speech, agents, org, workspace, agent = (
            self.sarvam_api_key,
            self.sarvam_agents_api_key,
            self.sarvam_org_id,
            self.sarvam_workspace_id,
            self.sarvam_agent_id,
        )
        if not (speech and agents and org and workspace and agent):
            return None
        return SarvamAccount(speech, agents, org, workspace, agent, self.sarvam_agent_version)

    @property
    def outbound_line(self) -> OutboundLine | None:
        """Absent while incomplete. An outbound call must name the agent's version.

        Sarvam sends each call's secret nonce back to our address, so that must be HTTPS.
        """
        connection, number = self.sarvam_connection_id, self.sarvam_phone_number
        is_complete = self.sarvam and self.sarvam_agent_version
        if not (connection and number and is_complete and self.app_origin.startswith("https://")):
            return None
        return OutboundLine(connection, number)

    @property
    def whatsapp(self) -> WhatsAppAccount | None:
        """Absent while switched off or incomplete. Messages are then only previews."""
        token, number = self.whatsapp_access_token, self.whatsapp_phone_number_id
        # Without the app secret we could send, but never learn what happened to a message.
        if not (self.messages_enabled and token and number and self.whatsapp_app_secret):
            return None
        return WhatsAppAccount(token, number)


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as error:
        names = ", ".join(sorted({str(item["loc"][0]).upper() for item in error.errors()}))
        raise SystemExit(f"Missing or invalid settings: {names}. See .env.example.") from None

from base64 import b64encode

import pytest

from app.core.config import load_settings

VALID = {
    "DATABASE_URL": "postgresql+psycopg://localhost/none",
    "APP_ORIGIN": "https://anueron.test",
    "PHONE_ENCRYPTION_KEY": b64encode(b"e" * 32).decode(),
    "PHONE_HASH_KEY": b64encode(b"h" * 32).decode(),
}


@pytest.mark.parametrize(
    ("change", "named"),
    [
        ({"PHONE_ENCRYPTION_KEY": ""}, "PHONE_ENCRYPTION_KEY"),
        ({"PHONE_ENCRYPTION_KEY": "not base64!"}, "PHONE_ENCRYPTION_KEY"),
        ({"PHONE_ENCRYPTION_KEY": b64encode(b"short").decode()}, "PHONE_ENCRYPTION_KEY"),
        ({"PHONE_HASH_KEY": VALID["PHONE_ENCRYPTION_KEY"]}, "PHONE_HASH_KEY"),
        ({"VOICE_TOOL_TOKEN": "too-short"}, "VOICE_TOOL_TOKEN"),
        ({"SIGN_UP_ENABLED": "true"}, "SIGN_UP_ENABLED"),
        ({"SIGN_UP_ENABLED": "true", "DAILY_SPEND_CAP_PAISE": "1"}, "SIGN_UP_ENABLED"),
        ({"SARVAM_ORG_ID": "org/../other"}, "SARVAM_ORG_ID"),
    ],
)
def test_a_bad_setting_stops_the_start_by_name_only(
    monkeypatch: pytest.MonkeyPatch, change: dict[str, str], named: str
) -> None:
    for name, value in (VALID | change).items():
        monkeypatch.setenv(name, value)
    with pytest.raises(SystemExit) as stopped:
        load_settings()
    assert str(stopped.value) == f"Missing or invalid settings: {named}. See .env.example."

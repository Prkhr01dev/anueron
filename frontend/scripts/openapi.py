"""Prints the API's schema. The API serves none on purpose, so types are generated from here."""

import json
import sys
from base64 import b64encode
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.core.config import Settings
from app.main import create_app

# Placeholders: nothing connects, and the real `.env` is never read.
settings = Settings(
    _env_file=None,
    database_url="postgresql+psycopg://localhost/none",
    app_origin="http://localhost:5173",
    phone_encryption_key=b64encode(bytes(32)).decode(),
    phone_hash_key=b64encode(bytes([1] * 32)).decode(),
)
json.dump(create_app(settings).openapi(), sys.stdout)

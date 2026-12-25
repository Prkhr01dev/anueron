"""Imports every model once, so Alembic and the tests see the whole schema."""

from app.actions import models as actions
from app.audit import models as audit
from app.calls import models as calls
from app.commerce import models as commerce
from app.contacts import models as contacts
from app.core.db import Base
from app.evidence import models as evidence
from app.identity import models as identity
from app.jobs import models as jobs
from app.notifications import models as notifications
from app.playbooks import models as playbooks
from app.sarvam import models as sarvam
from app.webhooks import models as webhooks

__all__ = [
    "Base",
    "actions",
    "audit",
    "calls",
    "commerce",
    "contacts",
    "evidence",
    "identity",
    "jobs",
    "notifications",
    "playbooks",
    "sarvam",
    "webhooks",
]

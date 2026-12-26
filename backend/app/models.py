"""Imports every model once, so Alembic and the tests see the whole schema."""

from app.actions import models as actions
from app.assistant import models as assistant
from app.audit import models as audit
from app.callers import models as callers
from app.calls import models as calls
from app.commerce import models as commerce
from app.contacts import models as contacts
from app.core.db import Base
from app.evidence import models as evidence
from app.identity import models as identity
from app.jobs import models as jobs
from app.notifications import models as notifications
from app.opt_outs import models as opt_outs
from app.playbooks import models as playbooks
from app.quotes import models as quotes
from app.sarvam import models as sarvam
from app.themes import models as themes
from app.webhooks import models as webhooks

__all__ = [
    "Base",
    "actions",
    "assistant",
    "audit",
    "callers",
    "calls",
    "commerce",
    "contacts",
    "evidence",
    "identity",
    "jobs",
    "notifications",
    "opt_outs",
    "playbooks",
    "quotes",
    "sarvam",
    "themes",
    "webhooks",
]

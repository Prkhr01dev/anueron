"""Tells the host whether this server can work. It never says what is wrong, only the log does."""

import asyncio
from functools import cache
from pathlib import Path
from typing import Literal

from alembic.script import ScriptDirectory
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.deps import SessionFactory, SessionFactoryDep
from app.core.errors import Unavailable
from app.core.logging import log_failure
from app.core.schemas import Schema
from app.identity.access import public

MIGRATIONS = Path(__file__).parents[1] / "migrations"
TIMEOUT_SECONDS = 3

router = APIRouter(tags=["health"])


class Health(Schema):
    status: Literal["ok"] = "ok"


class NotMigrated(Exception):
    """The database's schema is not the one this code was written for."""


@cache
def expected_versions() -> frozenset[str]:
    return frozenset(ScriptDirectory(str(MIGRATIONS)).get_heads())


async def check_database(sessions: SessionFactory) -> None:
    async with asyncio.timeout(TIMEOUT_SECONDS), sessions() as session:
        applied = await session.scalars(text("SELECT version_num FROM alembic_version"))
        if set(applied) != expected_versions():
            raise NotMigrated


@router.get("/health", dependencies=[Depends(public)])
async def health(sessions: SessionFactoryDep) -> Health:
    try:
        await check_database(sessions)
    except (SQLAlchemyError, OSError, NotMigrated) as failure:
        log_failure("health.failed", failure)
        raise Unavailable("Not ready.") from failure
    return Health()

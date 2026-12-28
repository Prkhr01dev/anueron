"""The only way into the demo, and the only place that knows whose demo it is."""

import hashlib
import hmac
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Cookie, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.deps import SessionFactoryDep, SettingsDep
from app.core.errors import NotFound, Unauthenticated
from app.core.limits import ClientIp, LimitsDep
from app.core.tenancy import acting_for

DEMO_COOKIE = "anueron_demo"


def pass_for(settings: Settings, key: str) -> str:
    """What the browser keeps instead of the key. Only the key from the private link gives one."""
    expected = settings.demo_key
    if settings.demo_business_id is None or expected is None:
        raise NotFound("The demo is not available.")
    if not hmac.compare_digest(key.encode(), expected.get_secret_value().encode()):
        raise Unauthenticated("This demo opens only with its private link.")
    return _pass(expected.get_secret_value())


def _pass(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


async def demo_session(
    sessions: SessionFactoryDep,
    settings: SettingsDep,
    limits: LimitsDep,
    ip: ClientIp,
    shown: Annotated[str, Cookie(alias=DEMO_COOKIE)] = "",
) -> AsyncIterator[AsyncSession]:
    """A transaction in which PostgreSQL itself refuses every change.

    All demo routes read through it, so they see the chosen business and no other.
    """
    limits.demo_by_ip.hit(ip)
    if settings.demo_business_id is None or settings.demo_key is None:
        raise NotFound("The demo is not available.")
    if not hmac.compare_digest(
        shown.encode(), _pass(settings.demo_key.get_secret_value()).encode()
    ):
        raise Unauthenticated("This demo opens only with its private link.")
    with acting_for(settings.demo_business_id):
        async with sessions() as session, session.begin():
            read_only = {"isolation_level": "REPEATABLE READ", "postgresql_readonly": True}
            await session.connection(execution_options=read_only)
            yield session


DemoSession = Annotated[AsyncSession, Depends(demo_session)]

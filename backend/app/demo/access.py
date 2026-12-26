"""The only way into the public demo, and the only place that knows whose demo it is."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import SessionFactoryDep, SettingsDep
from app.core.errors import NotFound
from app.core.limits import ClientIp, LimitsDep
from app.core.tenancy import acting_for


async def demo_session(
    sessions: SessionFactoryDep, settings: SettingsDep, limits: LimitsDep, ip: ClientIp
) -> AsyncIterator[AsyncSession]:
    """A transaction in which PostgreSQL itself refuses every change.

    All demo routes read through it, so they see the chosen business and no other.
    """
    limits.demo_by_ip.hit(ip)
    if settings.demo_business_id is None:
        raise NotFound("The demo is not available.")
    with acting_for(settings.demo_business_id):
        async with sessions() as session, session.begin():
            read_only = {"isolation_level": "REPEATABLE READ", "postgresql_readonly": True}
            await session.connection(execution_options=read_only)
            yield session


DemoSession = Annotated[AsyncSession, Depends(demo_session)]

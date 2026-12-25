from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.requests import HTTPConnection

from app.core.config import Settings

SessionFactory = async_sessionmaker[AsyncSession]


def session_factory(connection: HTTPConnection) -> SessionFactory:
    factory: SessionFactory = connection.app.state.session_factory
    return factory


SessionFactoryDep = Annotated[SessionFactory, Depends(session_factory)]


async def _session(factory: SessionFactoryDep) -> AsyncIterator[AsyncSession]:
    async with factory() as session:
        yield session


def settings(connection: HTTPConnection) -> Settings:
    loaded: Settings = connection.app.state.settings
    return loaded


SettingsDep = Annotated[Settings, Depends(settings)]
SessionDep = Annotated[AsyncSession, Depends(_session)]

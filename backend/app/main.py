from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from app.actions import routes as proposals
from app.calls import incoming_routes as incoming_calls
from app.calls import routes as calls
from app.commerce import routes as commerce
from app.contacts import routes as contacts
from app.core.config import Settings, load_settings
from app.core.db import create_engine, create_session_factory
from app.core.errors import install_error_handlers
from app.core.limits import Limits
from app.core.logging import configure_logging
from app.core.middleware import RequestGuard
from app.evidence import routes as evidence
from app.identity import routes as identity
from app.identity.access import undeclared_routes
from app.notifications import routes as notifications
from app.playbooks import routes as playbooks
from app.registry import all_actions
from app.results import routes as results
from app.sarvam.agents import VoiceAgents
from app.web import Screens
from app.webhooks import routes as webhooks


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    configure_logging()
    engine = create_engine(settings.database_url.get_secret_value())
    agents = VoiceAgents(settings.sarvam) if settings.sarvam else None

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        if agents:
            await agents.aclose()
        await engine.dispose()

    # No schema URL means no /docs either (SECURITY P5). Types are generated from `app.openapi()`.
    app = FastAPI(title="Anueron", openapi_url=None, lifespan=lifespan)
    app.state.session_factory = create_session_factory(engine)
    app.state.actions = all_actions()
    app.state.settings = settings
    app.state.limits = Limits()
    app.state.voice_agents = agents
    app.add_middleware(RequestGuard, origin=settings.app_origin)
    install_error_handlers(app)

    api = APIRouter(prefix="/api/v1")
    api.include_router(identity.router)
    api.include_router(playbooks.router)
    api.include_router(calls.router)
    api.include_router(evidence.router)
    api.include_router(incoming_calls.router)
    api.include_router(webhooks.router)
    api.include_router(contacts.router)
    api.include_router(proposals.router)
    api.include_router(commerce.router)
    api.include_router(notifications.router)
    api.include_router(results.router)
    app.include_router(api)
    if undeclared := list(undeclared_routes(app)):
        raise RuntimeError(f"Routes without declared access: {undeclared}")
    if settings.web_dir.is_dir():
        app.mount("/", Screens(directory=settings.web_dir, html=True))
    return app

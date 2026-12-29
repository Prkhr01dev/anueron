from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from app import health
from app.actions import routes as proposals
from app.assistant import routes as assistant
from app.assistant.service import Assistant
from app.calls import incoming_routes as incoming_calls
from app.calls import plan_routes as plan
from app.calls import routes as calls
from app.calls.starting import StartingCalls
from app.commerce import routes as commerce
from app.contacts import routes as contacts
from app.core.config import Settings, load_settings
from app.core.db import create_engine, create_session_factory
from app.core.errors import install_error_handlers
from app.core.limits import Limits
from app.core.logging import configure_logging
from app.core.middleware import RequestGuard
from app.dashboard import routes as dashboard
from app.demo import routes as demo
from app.demo import sharing_routes as demo_sharing
from app.evaluation import routes as evaluation
from app.evidence import routes as evidence
from app.files import routes as files
from app.files.formats import MAX_FILE_BYTES
from app.identity import routes as identity
from app.identity.access import undeclared_routes
from app.notifications import routes as notifications
from app.opt_outs import routes as opt_outs
from app.playbooks import routes as playbooks
from app.privacy import routes as privacy
from app.quotes import routes as quotes
from app.registry import TEMPLATES, all_actions
from app.results import routes as results
from app.runs import routes as runs
from app.sarvam.agents import VoiceAgents
from app.sarvam.deps import connect_models
from app.web import Screens
from app.webhooks import routes as webhooks


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    configure_logging()
    engine = create_engine(settings.database_url.get_secret_value())
    sessions = create_session_factory(engine)
    actions = all_actions()
    agents = VoiceAgents(settings.sarvam) if settings.sarvam else None
    models = connect_models(settings.sarvam, settings, sessions) if settings.sarvam else None

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        if agents:
            await agents.aclose()
        if models:
            await models.aclose()
        await engine.dispose()

    # No schema URL means no /docs either (SECURITY P5). Types are generated from `app.openapi()`.
    app = FastAPI(title="Anueron", openapi_url=None, lifespan=lifespan)
    app.state.session_factory = sessions
    app.state.actions = actions
    app.state.settings = settings
    app.state.limits = Limits()
    app.state.voice_agents = agents
    app.state.starting_calls = StartingCalls()
    app.state.language_models = models
    app.state.assistant = Assistant(sessions, settings, actions, TEMPLATES, models)
    app.add_middleware(
        RequestGuard,
        origin=settings.app_origin,
        websocket_origin=settings.websocket_origin,
        body_limits={"/api/v1/files/read": MAX_FILE_BYTES},
    )
    install_error_handlers(app)

    api = APIRouter(prefix="/api/v1")
    api.include_router(health.router)
    api.include_router(identity.router)
    api.include_router(assistant.router)
    api.include_router(playbooks.router)
    api.include_router(calls.router)
    api.include_router(plan.router)
    api.include_router(runs.router)
    api.include_router(evidence.router)
    api.include_router(opt_outs.router)
    api.include_router(incoming_calls.router)
    api.include_router(webhooks.router)
    api.include_router(contacts.router)
    api.include_router(files.router)
    api.include_router(privacy.router)
    api.include_router(proposals.router)
    api.include_router(commerce.router)
    api.include_router(notifications.router)
    api.include_router(results.router)
    api.include_router(quotes.router)
    api.include_router(demo.router)
    api.include_router(demo_sharing.router)
    api.include_router(dashboard.router)
    api.include_router(evaluation.router)
    app.include_router(api)
    if undeclared := list(undeclared_routes(app)):
        raise RuntimeError(f"Routes without declared access: {undeclared}")
    if settings.web_dir.is_dir():
        app.mount("/", Screens(directory=settings.web_dir, html=True))
    return app

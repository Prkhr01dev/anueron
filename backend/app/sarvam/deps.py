from typing import Annotated

from fastapi import Depends
from starlette.requests import HTTPConnection

from app.core.config import SarvamAccount, Settings
from app.core.deps import SessionFactory
from app.core.errors import Unavailable
from app.sarvam.chat import LanguageModels
from app.sarvam.usage import Spending


def connect_models(
    account: SarvamAccount, settings: Settings, sessions: SessionFactory
) -> LanguageModels:
    """One set for each process, all under the same spend caps."""
    return LanguageModels(
        account,
        Spending(sessions, settings.spend_caps),
        chat_model=settings.chat_model,
        decision_model=settings.decision_model,
        embedding_model=settings.embedding_model,
    )


def language_models(connection: HTTPConnection) -> LanguageModels:
    models: LanguageModels | None = connection.app.state.language_models
    if models is None:
        raise Unavailable("This needs the SARVAM settings listed in .env.example.")
    return models


LanguageModelsDep = Annotated[LanguageModels, Depends(language_models)]

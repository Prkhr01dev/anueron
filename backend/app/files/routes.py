from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.core.limits import LimitsDep
from app.files import service
from app.files.schemas import FileKind, FileReading
from app.identity.access import Owner
from app.sarvam.chat import LanguageModels

router = APIRouter(prefix="/files", tags=["files"])


async def _file(request: Request) -> bytes:
    """Any type is accepted here, because a browser only guesses it. The content decides."""
    return await request.body()


def _language_models(request: Request) -> LanguageModels | None:
    models: LanguageModels | None = request.app.state.language_models
    return models


@router.post("/read")
async def read_file(
    kind: FileKind,
    owner: Owner,
    limits: LimitsDep,
    models: Annotated[LanguageModels | None, Depends(_language_models)],
    body: Annotated[bytes, Depends(_file)],
) -> FileReading:
    limits.file_by_user.hit(str(owner.id))
    return await service.read_file(models, kind, body)

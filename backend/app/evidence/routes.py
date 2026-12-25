from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.core.deps import SessionDep, SettingsDep
from app.evidence import service
from app.evidence.ranges import ranged
from app.evidence.schemas import CheckedValue
from app.identity.access import SignedIn

router = APIRouter(prefix="/values", tags=["evidence"])


@router.get("/{value_id}/evidence")
async def get_evidence(value_id: UUID, user: SignedIn, session: SessionDep) -> CheckedValue:
    return await service.get_evidence(session, value_id, user)


@router.get(
    "/{value_id}/clip",
    response_class=Response,
    responses={status: {"content": {"audio/wav": {}}} for status in (200, 206)},
)
async def play_clip(
    value_id: UUID, user: SignedIn, session: SessionDep, settings: SettingsDep, request: Request
) -> Response:
    clip = await service.get_clip(session, settings.data_dir, value_id, user)
    return ranged(request, clip, "audio/wav", {"Cache-Control": "no-store"})

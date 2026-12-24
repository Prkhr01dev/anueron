from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.models import AuditEvent


def record(
    session: AsyncSession, actor_id: UUID | None, action: str, entity_id: UUID, **detail: object
) -> None:
    """Joins the caller's transaction. Detail holds IDs, counts and states, never personal data."""
    entity_type = action.partition(".")[0]
    session.add(
        AuditEvent(
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            detail=detail,
        )
    )

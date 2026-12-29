from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.registry import ActionRegistry
from app.audit.service import record
from app.core.db import JsonObject
from app.core.errors import Conflict, InvalidInput, StaleVersion, found
from app.core.ids import new_id
from app.core.quotas import require_room
from app.core.transactions import add_first, begin_unique
from app.playbooks import repository
from app.playbooks.models import Playbook, PlaybookVersion
from app.playbooks.repository import Summary
from app.playbooks.schemas import DraftEdit, SeenVersion
from app.playbooks.spec import PlaybookSpec

_KEY_TAKEN = (
    "Nothing was saved, because you already have a playbook with this short name."
    " Look for it under Playbooks."
)


@dataclass(frozen=True)
class PlaybookHistory:
    id: UUID
    key: str
    name: str
    versions: Sequence[PlaybookVersion]


async def get_playbook(session: AsyncSession, playbook_id: UUID) -> PlaybookHistory:
    playbook = found(await repository.playbook(session, playbook_id), "Playbook")
    versions = await repository.versions(session, playbook_id)
    return PlaybookHistory(playbook.id, playbook.key, playbook.name, versions)


async def list_playbooks(session: AsyncSession) -> Sequence[Summary]:
    return await repository.summaries(session)


async def create_playbook(
    session: AsyncSession, registry: ActionRegistry, spec: PlaybookSpec, owner_id: UUID
) -> PlaybookHistory:
    check_actions(spec, registry)
    playbook = Playbook(id=new_id(), key=spec.key, name=spec.name)
    draft = PlaybookVersion(playbook_id=playbook.id, version=1, revision=1, spec=_stored(spec))
    async with begin_unique(session, Conflict(_KEY_TAKEN)):
        await require_room(session, Playbook)
        await add_first(session, playbook)
        session.add(draft)
        _record(session, "playbook.created", draft, owner_id)
    return PlaybookHistory(playbook.id, playbook.key, playbook.name, [draft])


async def save_draft(
    session: AsyncSession,
    registry: ActionRegistry,
    playbook_id: UUID,
    edit: DraftEdit,
    owner_id: UUID,
) -> PlaybookVersion:
    check_actions(edit.spec, registry)
    async with session.begin():
        playbook = found(await repository.lock_playbook(session, playbook_id), "Playbook")
        if edit.spec.key != playbook.key:
            raise InvalidInput("spec.key: cannot change after the playbook is created")
        versions = await repository.versions(session, playbook_id)
        latest = versions[0]
        if latest.version != edit.version:
            raise StaleVersion
        _require_revision(latest, edit)
        if all(version.published_at is None for version in versions):
            playbook.name = edit.spec.name
        if latest.published_at is None:
            latest.spec = _stored(edit.spec)
            latest.revision += 1
            draft = latest
        else:
            await require_room(session, PlaybookVersion)
            draft = PlaybookVersion(
                playbook_id=playbook_id,
                version=latest.version + 1,
                revision=1,
                spec=_stored(edit.spec),
            )
            session.add(draft)
        _record(session, "playbook.edited", draft, owner_id)
    return draft


async def publish(
    session: AsyncSession,
    registry: ActionRegistry,
    playbook_id: UUID,
    seen: SeenVersion,
    owner_id: UUID,
) -> PlaybookVersion:
    async with session.begin():
        playbook = found(await repository.lock_playbook(session, playbook_id), "Playbook")
        version = found(await repository.version(session, playbook_id, seen.version), "Playbook")
        _require_revision(version, seen)
        if version.published_at is not None:
            return version
        # The draft may be older than the action list it was checked against.
        spec = PlaybookSpec.model_validate(version.spec)
        check_actions(spec, registry)
        playbook.name = spec.name
        version.published_at = datetime.now(UTC)
        version.published_by = owner_id
        _record(session, "playbook.published", version, owner_id)
    return version


def _record(session: AsyncSession, action: str, version: PlaybookVersion, owner_id: UUID) -> None:
    detail = {"version": version.version, "revision": version.revision}
    record(session, owner_id, action, version.playbook_id, **detail)


def check_actions(spec: PlaybookSpec, registry: ActionRegistry) -> None:
    """The checks a schema cannot make alone: they depend on which actions are registered."""
    field_types = {field.key: field.type for field in spec.fields}
    events = set()
    for index, rule in enumerate(spec.actions):
        action = registry.get(rule.use)
        if action is None:
            raise InvalidInput(f"actions.{index}.use: must be one of {', '.join(registry)}")
        if field_types[rule.source] is not action.accepts:
            raise InvalidInput(f"actions.{index}.from: must name a {action.accepts} field")
        events.add(action.emits)
    for index, notice in enumerate(spec.notify):
        if notice.on not in events:
            allowed = ", ".join(sorted(events)) or "nothing, because it has no actions"
            raise InvalidInput(f"notify.{index}.on: this playbook can announce {allowed}")


def _require_revision(version: PlaybookVersion, seen: SeenVersion) -> None:
    if version.revision != seen.revision:
        raise StaleVersion


def _stored(spec: PlaybookSpec) -> JsonObject:
    return spec.model_dump(mode="json", by_alias=True)

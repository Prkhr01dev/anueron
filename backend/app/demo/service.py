import asyncio
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import Utterance
from app.calls.recording import recording_path
from app.calls.repository import proposals, transcript
from app.core.errors import found
from app.core.paging import AnyRow, PageRequest
from app.core.roles import Role
from app.core.schemas import IST
from app.demo import repository
from app.demo.schemas import (
    DemoCall,
    DemoCallDetail,
    DemoCalls,
    DemoLine,
    DemoQuote,
    DemoRequest,
    DemoValue,
)
from app.evidence.clips import clip_ranges, cut
from app.evidence.models import FieldValue
from app.evidence.phones import mask_lines, without_phone_numbers
from app.evidence.repository import passages, quotes_of, values_of
from app.evidence.schemas import LineItem
from app.playbooks.spec import PlaybookField, PlaybookSpec
from app.results.service import RESPONDENTS


async def list_calls(session: AsyncSession, page: PageRequest) -> DemoCalls:
    calls = await repository.calls(session, page)
    return DemoCalls(
        respondents=RESPONDENTS,
        items=[DemoCall(**_heading(call)) for call in calls.items],
        next_before=calls.next_before,
    )


async def get_call(session: AsyncSession, data_dir: Path, call_id: UUID) -> DemoCallDetail:
    call = found(await repository.call(session, call_id), "Call")
    heard = await _hear(session, call_id)
    spoken = await quotes_of(session, call_id)
    answers = await values_of(session, call_id)
    values = []
    for asked in PlaybookSpec.model_validate(call.playbook_spec).fields:
        for answer in answers:
            if answer.field_key == asked.key:
                clip = await _clip_ranges(session, data_dir, call, answer.id, heard)
                quotes = [
                    DemoQuote(speaker=line.speaker, text=heard.shown[line.id])
                    for line in heard.lines
                    if line.id in spoken.get(answer.id, {})
                ]
                values.append(_value(asked, answer, quotes, has_clip=bool(clip)))
    return DemoCallDetail(
        respondents=RESPONDENTS,
        **_heading(call),
        values=values,
        requests=[
            DemoRequest(action=proposal.action, status=proposal.status)
            for proposal in await proposals(session, call_id)
        ],
    )


async def get_clip(session: AsyncSession, data_dir: Path, value_id: UUID) -> bytes:
    call = found(await repository.call_of_value(session, value_id), "Clip")
    heard = await _hear(session, call.id)
    ranges = await _clip_ranges(session, data_dir, call, value_id, heard)
    found(ranges or None, "Clip")
    return await asyncio.to_thread(cut, recording_path(data_dir, call.id), ranges)


@dataclass(frozen=True)
class _Heard:
    lines: Sequence[Utterance]
    shown: Mapping[UUID, str]
    """The same lines without phone numbers."""

    def has_phone_number(self, start_ms: int, end_ms: int) -> bool:
        return any(
            line.start_ms < end_ms and line.end_ms > start_ms and self.shown[line.id] != line.text
            for line in self.lines
        )


async def _hear(session: AsyncSession, call_id: UUID) -> _Heard:
    """Reads each speaker's lines as one, because a number may go on after an interruption."""
    lines = await transcript(session, call_id)
    shown: dict[UUID, str] = {}
    for speaker in {line.speaker for line in lines}:
        said = [line for line in lines if line.speaker is speaker]
        texts = mask_lines([line.text for line in said])
        shown |= {line.id: text for line, text in zip(said, texts, strict=True)}
    return _Heard(lines, shown)


async def _clip_ranges(
    session: AsyncSession, data_dir: Path, call: AnyRow, value_id: UUID, heard: _Heard
) -> list[tuple[int, int]]:
    """Empty when there is nothing to play, or when any part of it would say a phone number."""
    if call.recording_ms is None or not recording_path(data_dir, call.id).is_file():
        return []
    ranges = clip_ranges(await passages(session, value_id, Role.DEMO), call.recording_ms)
    return [] if any(heard.has_phone_number(*part) for part in ranges) else ranges


def _heading(call: AnyRow) -> dict[str, object]:
    return {
        "id": call.id,
        "playbook": call.playbook_spec["name"],
        "outcome": call.outcome,
        "day": call.started_at.astimezone(IST).date(),
    }


def _value(
    asked: PlaybookField, answer: FieldValue, quotes: list[DemoQuote], *, has_clip: bool
) -> DemoValue:
    return DemoValue(
        id=answer.id,
        question=asked.ask,
        type=asked.type,
        status=answer.status,
        value=_shown(answer.value),
        quotes=quotes,
        has_clip=has_clip,
    )


def _shown(value: object) -> DemoLine | str | int | float | None:
    match value:
        case dict():
            line = LineItem.model_validate(value)
            name, unit, item = (
                text and without_phone_numbers(text) for text in (line.name, line.unit, line.item)
            )
            return DemoLine(name=name, quantity=line.quantity, unit=unit, item=item)
        case str():
            return without_phone_numbers(value)
        case int() | float():
            # A number asked for as a figure can be a phone number too.
            text = without_phone_numbers(f"{value:.0f}")
            return value if text == f"{value:.0f}" else text
    return None

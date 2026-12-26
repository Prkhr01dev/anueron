"""Every answer with its status, the words behind it and a link to hear them (FR-13)."""

from collections.abc import Iterator
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.core.ids import new_id
from app.core.roles import Role
from app.core.spreadsheets import Export, Link, Value, words
from app.evidence.models import ValueStatus
from app.evidence.schemas import LineItem
from app.results.schemas import CallResult, ResultExport, ResultValue
from app.results.service import results_to_export

_COLUMNS = (
    *("Respondents", "Call started (IST)", "Playbook", "Version", "Call result"),
    *("Question", "Answer", "Status", "Why it needs a look", "What was said", "Evidence"),
)


async def export_results(
    session: AsyncSession, query: ResultExport, user_id: UUID, role: Role, app_origin: str
) -> Export:
    page = await results_to_export(session, query, role)
    async with session.begin():
        record(session, user_id, "result.exported", new_id(), count=len(page.items))
    return Export(
        name="results",
        about=f"{page.respondents}. What callers answered, from Anueron.",
        columns=_COLUMNS,
        rows=[(page.respondents, *row) for call in page.items for row in _rows(call, app_origin)],
        is_cut=page.next_before is not None,
    )


def _rows(call: CallResult, app_origin: str) -> Iterator[tuple[Value, ...]]:
    url = f"{app_origin}/calls/{call.id}"
    about = (call.started_at, call.playbook, call.playbook_version, words(call.outcome))
    if not call.values:
        yield (*about, None, None, None, None, None, Link("Open the call", url))
    for value in call.values:
        heard = f"{url}?line={value.quotes[0].utterance_id}" if value.quotes else url
        yield (
            *about,
            value.question,
            _answer(value),
            words(value.status),
            words(value.review_reason) if value.review_reason else None,
            " / ".join(f"{quote.speaker}: {quote.text}" for quote in value.quotes) or None,
            Link("Hear it" if value.quotes else "Open the call", heard),
        )


def _answer(answer: ResultValue) -> Value:
    """Something that needs a look is written with a question mark, so nobody adds it up."""
    match answer.value:
        case bool() | None:
            return None
        case int() | float() as number:
            shown: str | int | float = number
        case dict() as item:
            line = LineItem.model_validate(item)
            quantity = "?" if line.quantity is None else f"{line.quantity:g}"
            shown = f"{line.item or line.name or '?'} × {quantity} {line.unit or ''}".strip()
        case other:
            shown = str(other)
    return shown if answer.status is ValueStatus.VERIFIED else f"{shown} ?"

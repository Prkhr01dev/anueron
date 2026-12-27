from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.schemas import FailedJob
from app.calls.selection import CallOutcome, CallSelection
from app.calls.spending import paused_calls
from app.core.errors import found
from app.core.fields import PERSONAL
from app.core.paging import AnyRow, Slice
from app.core.roles import Role
from app.core.schemas import IST
from app.evidence.models import FieldValue
from app.evidence.privacy import shown_to
from app.evidence.schemas import Quote
from app.jobs.queue import failed_jobs, has_open_jobs
from app.playbooks.repository import playbook as find_playbook
from app.playbooks.spec import NumberField, PlaybookSpec
from app.results import repository
from app.results.metrics import (
    CALLS,
    MIN_FOR_AVERAGE,
    Aggregate,
    Catalogue,
    Group,
    Measure,
    MetricQuery,
    Question,
    Source,
    load_catalogue,
    measure,
)
from app.results.schemas import (
    Answer,
    CallCounts,
    CallResult,
    ChoiceCount,
    DailySummary,
    Finding,
    ResultExport,
    ResultFilter,
    ResultsPage,
    ResultValue,
    SimulatedRespondents,
    SummaryQuery,
    SummaryStatus,
    Waiting,
    WaitingCall,
    WaitingMessage,
    WaitingProposal,
    WaitingValue,
)
from app.themes.service import themes_on

# True of every call so far (PRD 9). Calls with real customers would first need a column that
# tells the two apart.
RESPONDENTS: SimulatedRespondents = "Simulated respondents"
_SHOWN_ANSWERS = 5


async def list_results(session: AsyncSession, query: ResultFilter, role: Role) -> ResultsPage:
    async with repository.snapshot(session):
        page = await repository.results(session, query, role)
        return await _with_values(session, page, role)


async def results_to_export(session: AsyncSession, query: ResultExport, role: Role) -> ResultsPage:
    async with repository.snapshot(session):
        page = await repository.results_to_export(session, query, role)
        # A file can go anywhere, so phone numbers and addresses are hidden in it for everyone.
        return await _with_values(session, page, Role.DEMO)


async def _with_values(session: AsyncSession, page: Slice[AnyRow], shown_as: Role) -> ResultsPage:
    values = await repository.values_of(session, [call.id for call in page.items])
    quotes = await repository.quotes_for(session, [value.id for value in values])
    by_field = defaultdict(list)
    for value in values:
        by_field[value.call_id, value.field_key].append(value)
    return ResultsPage(
        respondents=RESPONDENTS,
        items=[_call_result(call, by_field, quotes, shown_as) for call in page.items],
        next_before=page.next_before,
    )


async def daily_summary(session: AsyncSession, query: SummaryQuery, role: Role) -> DailySummary:
    today = datetime.now(IST).date()
    day = query.date or today
    selection = CallSelection(date=day, playbook=query.playbook)
    async with repository.snapshot(session):
        if query.playbook:
            found(await find_playbook(session, query.playbook), "Playbook")
        catalogue = await load_catalogue(session)
        calls = await call_counts(session, catalogue, selection, role)
        waiting = await _waiting(session, selection, role)
        failed = sum(call.outcome is CallOutcome.PROCESSING for call in waiting.calls)
        finished = (
            day < today  # Until midnight another call may still start.
            and calls.processing == failed
            and not await has_open_jobs(session, repository.calls_in(selection, role))
        )
        return DailySummary(
            respondents=RESPONDENTS,
            date=day,
            status=SummaryStatus.FINAL if finished else SummaryStatus.SO_FAR,
            updated_at=await repository.last_change(session, selection, role),
            calls=calls,
            findings=await findings(session, catalogue, selection, role),
            themes=await themes_on(session, day, query.playbook, role),
            waiting=waiting,
        )


def _call_result(
    call: AnyRow,
    values: Mapping[tuple[UUID, str], Sequence[FieldValue]],
    quotes: Mapping[UUID, list[Quote]],
    role: Role,
) -> CallResult:
    spec = PlaybookSpec.model_validate(call.playbook_spec)
    hidden = {asked.key for asked in spec.fields if asked.type in PERSONAL}
    if role is not Role.DEMO:
        hidden = set()
    # Another answer may stand in the same words.
    private = {
        quote.utterance_id
        for (call_id, key), answers in values.items()
        if call_id == call.id and key in hidden
        for value in answers
        for quote in quotes.get(value.id, [])
    }
    return CallResult(
        id=call.id,
        playbook_id=call.playbook_id,
        playbook=spec.name,
        playbook_version=call.playbook_version,
        outcome=call.outcome,
        started_at=call.started_at,
        values=[
            ResultValue(
                id=value.id,
                field_key=asked.key,
                question=asked.ask,
                type=asked.type,
                item_index=value.item_index,
                status=value.status,
                review_reason=value.review_reason,
                value=shown,
                quotes=words,
            )
            for asked in spec.fields
            for value in values.get((call.id, asked.key), [])
            for shown, words in [
                shown_to(
                    role,
                    None if asked.key in hidden else value.value,
                    [
                        quote
                        for quote in quotes.get(value.id, [])
                        if quote.utterance_id not in private
                    ],
                )
            ]
        ],
    )


async def call_counts(
    session: AsyncSession, catalogue: Catalogue, selection: CallSelection, role: Role
) -> CallCounts:
    by_outcome = MetricQuery(CALLS, group=Group.OUTCOME, filters=selection)
    attempted = await measure(session, catalogue, by_outcome, role)
    only_connected = selection.model_copy(update={"outcome": CallOutcome.CONNECTED})
    connected = await measure(session, catalogue, MetricQuery(CALLS, filters=only_connected), role)
    return CallCounts(
        attempted=attempted.sample_size,
        connected=connected.sample_size,
        **{group.name: len(group.sources) for group in attempted.groups},
    )


async def findings(
    session: AsyncSession, catalogue: Catalogue, selection: CallSelection, role: Role
) -> list[Finding]:
    """One for each question that was answered, or not answered clearly, in these calls."""
    measured = []
    for name, question in catalogue.items():
        if selection.playbook in (None, question.playbook_id):
            query = (
                MetricQuery(name, Aggregate.AVERAGE, filters=selection)
                if isinstance(question.field, NumberField)
                else MetricQuery(name, group=Group.ANSWER, filters=selection)
            )
            result = await measure(session, catalogue, query, role)
            if result.sources or result.excluded:
                measured.append((name, question, result))
    shown = [source.id for *_, result in measured for source in result.sources[:_SHOWN_ANSWERS]]
    values = await repository.values_by_id(session, shown)
    quotes = await repository.quotes_for(session, shown)
    return [
        _finding(
            name,
            question,
            result,
            _answers(result.sources[:_SHOWN_ANSWERS], values, quotes, role),
        )
        for name, question, result in measured
    ]


def _answers(
    sources: Sequence[Source],
    values: Mapping[UUID, FieldValue],
    quotes: Mapping[UUID, list[Quote]],
    role: Role,
) -> list[Answer]:
    return [
        Answer.model_validate(
            {
                "value_id": source.id,
                "call_id": source.call_id,
                "value": value,
                "quotes": words,
            }
        )
        for source in sources
        for value, words in [shown_to(role, values[source.id].value, quotes.get(source.id, []))]
    ]


def _finding(name: str, question: Question, result: Measure, answers: list[Answer]) -> Finding:
    is_number = isinstance(question.field, NumberField)
    choices = [
        ChoiceCount(option=group.name, count=len(group.sources), call_ids=_call_ids(group.sources))
        for group in result.groups
    ]
    return Finding(
        metric=name,
        playbook_id=question.playbook_id,
        playbook=question.playbook,
        question=question.field.ask,
        type=question.field.type,
        sample_size=result.sample_size,
        call_ids=_call_ids(result.sources),
        excluded_count=result.excluded_count,
        excluded_call_ids=_call_ids(result.excluded),
        average=result.value if is_number else None,
        choices=choices if choices and result.sample_size >= MIN_FOR_AVERAGE else None,
        answers=answers,
    )


def _call_ids(sources: Sequence[Source]) -> list[UUID]:
    return [source.call_id for source in sources]


async def _unread_calls(
    session: AsyncSession, selection: CallSelection, role: Role
) -> list[WaitingCall]:
    """Whose reading failed for good, or waits for money."""
    calls = repository.calls_in(selection, role)
    jobs = await failed_jobs(session, calls)
    failed = {job.subject_id: FailedJob(kind=job.kind, error=job.error or "") for job in jobs}
    paused = await paused_calls(session, calls)
    return [
        WaitingCall(
            call_id=call.id,
            started_at=call.started_at,
            outcome=call.outcome,
            failed_job=failed.get(call.id),
            paused_by=paused.get(call.id),
        )
        for call in await repository.outcomes(session, {*failed, *paused})
    ]


async def _waiting(session: AsyncSession, selection: CallSelection, role: Role) -> Waiting:
    proposals = await repository.undecided_proposals(session, selection, role)
    values = await repository.unclear_values(session, selection, role)
    messages = await repository.failed_messages(session, selection, role)
    return Waiting(
        calls=await _unread_calls(session, selection, role),
        proposals=[WaitingProposal(**row._mapping) for row in proposals],
        values=[WaitingValue(**row._mapping) for row in values],
        messages=[WaitingMessage(**row._mapping) for row in messages],
    )

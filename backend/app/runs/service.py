"""Planning, launching and stopping a run (FR-5). Launching calls exactly what was seen."""

import hashlib
import json
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.calls import repository as calls
from app.calls.browser import CALLS_ARE_OFF
from app.calls.ending import MAX_COST_PAISE
from app.calls.models import (
    OPEN_STATES,
    Call,
    CallSource,
    CallState,
    Direction,
    NotCalled,
    Run,
    RunPerson,
)
from app.calls.spending import cap_passed
from app.core.config import Settings
from app.core.errors import Conflict, found
from app.core.ids import new_id
from app.core.paging import AnyRow, PageRequest, Slice
from app.core.quotas import require_room
from app.core.transactions import add_first, begin_unique
from app.identity.repository import may_reach_people
from app.jobs.queue import enqueue
from app.playbooks import repository as playbooks
from app.playbooks.disclosure import spoken_opening
from app.playbooks.models import PlaybookVersion
from app.playbooks.spec import Direction as PlaybookDirection
from app.playbooks.spec import PlaybookSpec
from app.runs import repository
from app.runs.gate import phone_problem
from app.runs.people import can_call, why_not_called
from app.runs.schemas import (
    ExcludedPeople,
    Exclusion,
    NewRun,
    People,
    PeopleInState,
    PersonInRun,
    PlannedPerson,
    RunPlan,
    RunPreview,
    RunState,
    RunSummary,
)

PLACE_CALL = "place_call"
SHOWN = 100
_OVER_CAP = "These calls could cost more than the spending limit allows. Choose fewer people."
_WHY_NOT = {
    NotCalled.CALLS_OFF: CALLS_ARE_OFF,
    NotCalled.NOT_DECLARED: "Our number is not declared for automated calls yet.",
    NotCalled.NOT_SET_UP: "No phone number is set up for outgoing calls.",
    NotCalled.NOT_ALLOWED: "Phone calls are not switched on for your business yet.",
}


@dataclass(frozen=True)
class _Plan:
    version: PlaybookVersion
    eligible: Sequence[AnyRow]
    excluded: dict[Exclusion, list[AnyRow]]
    problem: NotCalled | None
    highest_cost_paise: int
    is_over_cap: bool
    seen: str


async def preview(session: AsyncSession, settings: Settings, plan: RunPlan) -> RunPreview:
    planned = await _plan(session, settings, plan)
    spec = PlaybookSpec.model_validate(planned.version.spec)
    return RunPreview(
        playbook_version=planned.version.version,
        spoken_opening=spoken_opening(spec, plan.message),
        eligible=People(count=len(planned.eligible), items=_shown(planned.eligible)),
        excluded=[
            ExcludedPeople(reason=reason, count=len(people), items=_shown(people))
            for reason in Exclusion
            if (people := planned.excluded.get(reason))
        ],
        highest_cost_paise=planned.highest_cost_paise,
        is_over_cap=planned.is_over_cap,
        calls_are_off=planned.problem is NotCalled.CALLS_OFF,
        can_dial=planned.problem is None,
        why_not=_WHY_NOT[planned.problem] if planned.problem else None,
        seen=planned.seen,
    )


async def launch(
    session: AsyncSession, settings: Settings, new_run: NewRun, owner_id: UUID
) -> RunSummary:
    changed = Conflict("The people or the playbook changed. Look at the plan again.")
    async with begin_unique(session, changed):
        # Launches and calls take turns, so the plan below cannot change before it is saved.
        await calls.lock_spending(session)
        plan = await _plan(session, settings, new_run)
        if plan.problem is NotCalled.CALLS_OFF:
            raise Conflict(CALLS_ARE_OFF)
        if plan.seen != new_run.seen:
            raise changed
        if not plan.eligible:
            raise Conflict("Nobody in this selection can be called.")
        if plan.is_over_cap:
            raise Conflict(_OVER_CAP)
        by_phone = plan.problem is None
        await require_room(session, Run)
        await require_room(session, RunPerson, len(plan.eligible))
        if by_phone:
            await require_room(session, Call, len(plan.eligible))
        run = Run(
            id=new_id(),
            playbook_version_id=plan.version.id,
            launched_by=owner_id,
            source=CallSource.PHONE if by_phone else CallSource.BROWSER,
            message=new_run.message,
        )
        await add_first(session, run)
        people = [RunPerson(run_id=run.id, contact_id=person.id) for person in plan.eligible]
        await add_first(session, *people)
        if by_phone:
            await _queue_calls(session, run, plan)
        record(
            session,
            owner_id,
            "run.launched",
            run.id,
            people=len(people),
            source=run.source,
            version=plan.version.version,
            is_not_advertising=new_run.is_not_advertising,
        )
    return await get_run(session, run.id)


async def _queue_calls(session: AsyncSession, run: Run, plan: _Plan) -> None:
    for person in plan.eligible:
        call = Call(
            id=new_id(),
            playbook_version_id=run.playbook_version_id,
            playbook_spec=plan.version.spec,
            run_id=run.id,
            contact_id=person.id,
            attempt=1,
            direction=Direction.OUTBOUND,
            source=CallSource.PHONE,
            state=CallState.QUEUED,
            cost_paise=MAX_COST_PAISE,
        )
        session.add(call)
        await enqueue(session, PLACE_CALL, call.id)


async def list_runs(session: AsyncSession, page: PageRequest) -> Slice[RunSummary]:
    found_runs = await repository.runs(session, page)
    return Slice(await _summaries(session, found_runs.items), found_runs.next_before)


async def get_run(session: AsyncSession, run_id: UUID) -> RunSummary:
    row = found(await repository.run(session, run_id), "Run")
    [summary] = await _summaries(session, [row])
    return summary


async def list_people(session: AsyncSession, run_id: UUID, page: PageRequest) -> Slice[PersonInRun]:
    found(await repository.run(session, run_id), "Run")
    rows = await repository.people(session, run_id, page)
    people = [
        PersonInRun(
            **_person(row).model_dump(),
            call_id=row.call_id,
            state=row.state,
            refusal=why_not_called(row),
            can_call=can_call(row),
        )
        for row in rows.items
    ]
    return Slice(people, rows.next_before)


async def stop(session: AsyncSession, run_id: UUID, staff_id: UUID) -> None:
    """Calls not yet dialled are cancelled. One that is going on ends by itself."""
    async with session.begin():
        run = found(await repository.lock_run(session, run_id), "Run")
        if run.stopped_at is None:
            run.stopped_at, run.stopped_by = datetime.now(UTC), staff_id
            await repository.cancel_queued(session, run_id)
            record(session, staff_id, "run.stopped", run_id)


async def _plan(session: AsyncSession, settings: Settings, plan: RunPlan) -> _Plan:
    """Preview and launch both come here, so they cannot differ."""
    version = await playbooks.newest_published(session, plan.playbook_id, datetime.now(UTC))
    if version is None:
        found(await playbooks.playbook(session, plan.playbook_id), "Playbook")
        raise Conflict("Publish this playbook before you call people with it.")
    if version.spec["direction"] == PlaybookDirection.INBOUND:
        raise Conflict("This playbook only answers calls.")
    people = await repository.audience(session, plan.audience)
    if len(people) < len(set(plan.audience.contact_ids)):
        found(None, "One of these contacts")
    eligible = [person for person in people if person.exclusion is None]
    excluded = defaultdict(list)
    for person in people:
        if person.exclusion:
            excluded[Exclusion(person.exclusion)].append(person)
    problem = phone_problem(settings, may_reach_people=await may_reach_people(session))
    highest = len(eligible) * MAX_COST_PAISE
    cap = await cap_passed(session, settings.spend_caps, highest)
    return _Plan(
        version=version,
        eligible=eligible,
        excluded=excluded,
        problem=problem,
        highest_cost_paise=highest,
        is_over_cap=problem is None and cap is not None,
        seen=_digest(
            str(version.id),
            plan.message,
            problem is None,
            sorted(str(person.id) for person in eligible),
        ),
    )


def _digest(*seen: object) -> str:
    return hashlib.sha256(json.dumps(seen).encode()).hexdigest()


async def _summaries(session: AsyncSession, runs: Sequence[AnyRow]) -> list[RunSummary]:
    counts: dict[UUID, list[PeopleInState]] = defaultdict(list)
    for row in await repository.counts(session, [run.id for run in runs]):
        counts[row.run_id].append(PeopleInState(state=row.state, count=row.count))
    return [
        RunSummary(
            **run._mapping,
            state=_state(run, counts[run.id]),
            people=sum(each.count for each in counts[run.id]),
            counts=counts[run.id],
        )
        for run in runs
    ]


def _state(run: AnyRow, counts: Sequence[PeopleInState]) -> RunState:
    if run.stopped_at:
        return RunState.STOPPED
    is_open = any(each.state is None or each.state in OPEN_STATES for each in counts)
    return RunState.LIVE if is_open else RunState.FINISHED


def _shown(people: Sequence[AnyRow]) -> list[PlannedPerson]:
    return [_person(person) for person in people[:SHOWN]]


def _person(row: AnyRow) -> PlannedPerson:
    return PlannedPerson(id=row.id, name=row.name, kind=row.kind, phone_last4=row.phone_last4)

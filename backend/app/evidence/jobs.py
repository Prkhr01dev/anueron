"""After the transcript: write down the values, check each one, then propose what they ask for."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.proposing import propose
from app.actions.registry import ActionRegistry
from app.calls import repository as calls
from app.calls.jobs import EXTRACT
from app.calls.models import CallState, Speaker, Utterance
from app.core.db import JsonObject
from app.core.deps import SessionFactory
from app.core.external import ExternalFailure
from app.core.fields import FieldType
from app.core.ids import new_id
from app.core.logging import log_event
from app.core.prompts import Prompt, read_prompt
from app.core.schemas import IST, Schema
from app.core.transactions import add_first
from app.evidence import extraction, repository
from app.evidence.checks import Exchange, find_problem
from app.evidence.extraction import Draft, ItemList
from app.evidence.models import FieldValue, ReviewReason, ValueEvidence, ValueStatus
from app.evidence.schemas import LineItem
from app.evidence.warnings import warning_for
from app.jobs.queue import enqueue
from app.jobs.runner import JobKind
from app.playbooks.spec import PlaybookSpec
from app.sarvam.chat import LanguageModels
from app.sarvam.usage import Purpose
from app.themes.service import request_themes

VERIFY = "verify"


@dataclass(frozen=True)
class _Heard:
    """A transcribed call, as both jobs need it."""

    id: UUID
    spec: PlaybookSpec
    called_on: date
    lines: Sequence[Utterance]


@dataclass(frozen=True)
class EvidenceJobs:
    sessions: SessionFactory
    models: LanguageModels
    actions: ActionRegistry
    items: ItemList
    threshold: float
    extract_prompt: Prompt = field(default_factory=lambda: read_prompt("extract_values.v3"))
    check_prompt: Prompt = field(default_factory=lambda: read_prompt("check_value.v1"))

    @property
    def kinds(self) -> Mapping[str, JobKind]:
        return {
            EXTRACT: JobKind(self.extract, attempts=4, paid=True),
            VERIFY: JobKind(self.verify, attempts=4, paid=True),
        }

    async def extract(self, call_id: UUID) -> None:
        """Runs once to the end. Replacing values later would undo what `verify` has settled."""
        async with self.sessions() as session:
            if await repository.has_values(session, call_id):
                return
            call = await _heard(session, call_id)
            asks_for_items = any(each.type is FieldType.LINE_ITEMS for each in call.spec.fields)
            names = await self.items.names(session) if asks_for_items else []
        drafts = await self._ask_for_values(call, names)
        async with self.sessions() as session, session.begin():
            saved = await calls.lock_call(session, call_id)
            if saved is None or saved.erased_at or await repository.has_values(session, call_id):
                return
            drafts = await extraction.match_items(session, drafts, self.items)
            await self._save(session, call_id, drafts)
            await enqueue(session, VERIFY, call_id)

    async def verify(self, call_id: UUID) -> None:
        """The only place that can mark a value verified."""
        async with self.sessions() as session:
            call = await _heard(session, call_id)
            waiting = [
                value
                for value in await repository.values_of(session, call_id)
                if value.review_reason is ReviewReason.NOT_CHECKED
            ]
            quotes = await repository.quotes_of(session, call_id)
        results, to_ask = _check(call, waiting, quotes)
        failure: ExternalFailure | None = None
        try:
            scores = await self._ask_prism(call, to_ask)
        except ExternalFailure as error:
            # The values stay unchecked, and a person can already work on the proposal.
            failure, scores = error, {}
        for value in to_ask:
            if (score := scores.get(value.id)) is not None:
                results[value.id] = self._judge(call, score, quotes[value.id])
        async with self.sessions() as session, session.begin():
            await calls.lock_call(session, call_id)
            for value_id, result in results.items():
                await repository.settle(session, value_id, **result)
            await self._propose(session, call)
            if not failure:
                await request_themes(
                    session, call.id, call.spec, call.called_on, self.models.chat_model
                )
        if failure:
            raise failure

    async def _ask_for_values(self, call: _Heard, products: Sequence[str]) -> list[Draft]:
        if not any(line.speaker is Speaker.CONTACT for line in call.lines):
            return extraction.nothing_stated(call.spec)
        answers = await self.models.write_json(
            extraction.answer_shape(call.spec),
            self.extract_prompt.text,
            extraction.call_data(call.lines, call.called_on)
            | {"questions": extraction.questions(call.spec), "products": list(products)},
            Purpose(self.extract_prompt.version, call.id),
        )
        drafts = extraction.read_answers(call.spec, answers, call.lines)
        return extraction.without_taken_off(drafts, call.lines)

    async def _save(self, session: AsyncSession, call_id: UUID, drafts: Sequence[Draft]) -> None:
        ids = [new_id() for _ in drafts]
        values = [
            FieldValue(
                id=value_id,
                call_id=call_id,
                field_key=draft.field_key,
                item_index=draft.item_index,
                status=draft.status,
                review_reason=(draft.problem or ReviewReason.NOT_CHECKED)
                if draft.status is ValueStatus.NEEDS_REVIEW
                else None,
                value=draft.value.model_dump(mode="json")
                if isinstance(draft.value, Schema)
                else draft.value,
                model=self.models.chat_model,
                prompt_version=self.extract_prompt.version,
            )
            for value_id, draft in zip(ids, drafts, strict=True)
        ]
        await add_first(session, *values)
        session.add_all(
            ValueEvidence(
                field_value_id=value_id, utterance_id=utterance_id, call_id=call_id, quote=quote
            )
            for value_id, draft in zip(ids, drafts, strict=True)
            for utterance_id, quote in draft.quotes.items()
        )
        log_event("call.extracted", call_id=call_id, values=len(values))

    async def _ask_prism(self, call: _Heard, values: Sequence[FieldValue]) -> Mapping[UUID, float]:
        if not values:
            return {}
        asked = {each.key: each.ask for each in call.spec.fields}
        scores = await self.models.probabilities(
            extraction.call_data(call.lines, call.called_on),
            {
                str(value.id): {
                    "rules": self.check_prompt.text,
                    "question": asked[value.field_key],
                    "answer": _as_answer(value.value),
                }
                for value in values
            },
            Purpose(self.check_prompt.version, call.id),
        )
        return {value.id: scores[str(value.id)] for value in values}

    def _judge(self, call: _Heard, score: float, quotes: Mapping[UUID, str]) -> JsonObject:
        if score < self.threshold:
            return {"prism_score": score, "review_reason": ReviewReason.NOT_SURE}
        cited = Exchange(call.lines, quotes, ()).from_contact
        return {
            "prism_score": score,
            "review_reason": None,
            "status": ValueStatus.VERIFIED,
            "confirmed_by_utterance_id": cited[-1].id,
        }

    async def _propose(self, session: AsyncSession, call: _Heard) -> None:
        saved = await repository.values_of(session, call.id)
        fields = {asked.key: asked for asked in call.spec.fields}
        for rule in call.spec.actions:
            values = [
                value
                for value in saved
                if value.field_key == rule.source
                and value.status in (ValueStatus.VERIFIED, ValueStatus.NEEDS_REVIEW)
            ]
            if not values:
                continue  # Nothing was asked for, so there is nothing to approve.
            also = _also(call.spec, self.actions[rule.use].also, saved)
            doubts = [value for value in values if value.status is not ValueStatus.VERIFIED]
            doubts += [value for value in also.values() if value.status is ValueStatus.NEEDS_REVIEW]
            await propose(
                session,
                self.actions,
                call.id,
                rule.use,
                [
                    value.value
                    for value in values
                    # Nobody can approve what the business does not have. The warning tells of it.
                    if value.review_reason is not ReviewReason.NO_MATCH
                ],
                {part: value.value for part, value in also.items() if value.value is not None},
                [warning_for(value, fields[value.field_key]) for value in doubts],
            )


def _also(
    spec: PlaybookSpec, parts: Mapping[str, FieldType], saved: Sequence[FieldValue]
) -> dict[str, FieldValue]:
    """The answers for the parts of an action that no rule in the playbook names."""
    keys = {asked.type: asked.key for asked in reversed(spec.fields)}
    answers = {value.field_key: value for value in saved}
    found = {part: answers.get(keys.get(type_, "")) for part, type_ in parts.items()}
    return {part: value for part, value in found.items() if value}


async def _heard(session: AsyncSession, call_id: UUID) -> _Heard:
    call = await calls.call(session, call_id)
    if call is None or call.state is not CallState.COMPLETED:
        raise ExternalFailure("no_transcript")
    return _Heard(
        id=call.id,
        spec=PlaybookSpec.model_validate(call.playbook_spec),
        called_on=(call.started_at or call.created_at).astimezone(IST).date(),
        lines=await calls.transcript(session, call_id),
    )


def _check(
    call: _Heard, values: Sequence[FieldValue], quotes: Mapping[UUID, dict[UUID, str]]
) -> tuple[dict[UUID, JsonObject], list[FieldValue]]:
    """What the code can already reject, and the values that Prism must still judge."""
    fields = {asked.key: asked for asked in call.spec.fields}
    cited_anywhere = {line for cited in quotes.values() for line in cited}
    rejected: dict[UUID, JsonObject] = {}
    passed = []
    for value in values:
        exchange = Exchange(call.lines, quotes.get(value.id, {}), cited_anywhere)
        problem = find_problem(fields[value.field_key], value.value, exchange, call.called_on)
        if problem:
            rejected[value.id] = {"review_reason": problem}
        else:
            passed.append(value)
    return rejected, passed


def _as_answer(value: object) -> object:
    if not isinstance(value, dict):
        return value
    item = LineItem.model_validate(value)
    return {
        "item": item.name,
        "catalogue name": item.item,
        "quantity": item.quantity,
        "unit": item.unit,
    }

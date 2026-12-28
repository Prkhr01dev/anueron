"""One turn, step by step: the model picks from a fixed list, code does what was picked, and a
second request words an answer or drafts a playbook. No database session is open meanwhile."""

from asyncio import gather
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from app.actions.registry import ActionRegistry
from app.assistant import wording
from app.assistant.choice import (
    MAY_CALL,
    OWNER_INTENTS,
    Answer,
    Choice,
    Intent,
    Refusal,
    Tool,
    check_choice,
)
from app.assistant.context import KnownPlaybook, Turn, load_turn
from app.assistant.figures import Fact, cites, fill, list_problems, outline, problems_in
from app.assistant.lookups import Reader, Result
from app.assistant.plans import (
    CALLS_CARD,
    Outcome,
    Planner,
    Unclear,
    say,
    settle_playbook,
    upload_card,
)
from app.assistant.schemas import MAX_SUGGESTIONS, NewMessage, PlaybookDraftCard, Step, UploadCard
from app.assistant.wording import Tongue, in_hindi, tongue_of
from app.core.config import Settings
from app.core.db import JsonObject
from app.core.deps import SessionFactory
from app.core.prompts import Prompt, read_prompt
from app.core.roles import Role
from app.identity.schemas import CurrentUser
from app.playbooks.drafting import Drafter, DraftRequest
from app.playbooks.schemas import SeenVersion
from app.playbooks.service import get_playbook
from app.playbooks.spec import PlaybookSpec
from app.sarvam.chat import LanguageModels
from app.sarvam.strict import Rejected, write_checked

type OnStep = Callable[[Step], None]
"""Told when each step begins, for the person who waits."""

_LONGEST_SUGGESTION = 80
_LONGEST_WISH = 200
_REFUSALS = {
    Refusal.ADVERTISING: wording.NO_ADVERTISING,
    Refusal.BUYING_NUMBERS: wording.NO_BOUGHT_NUMBERS,
    Refusal.MONEY: wording.NO_MONEY,
    Refusal.HEALTH: wording.NO_HEALTH,
    Refusal.WITHOUT_A_PERSON: wording.A_PERSON_DECIDES,
    Refusal.NO_DATA: wording.NO_DATA,
    Refusal.NOT_POSSIBLE: wording.NOT_POSSIBLE,
}


@dataclass(frozen=True)
class Pipeline:
    settings: Settings
    actions: ActionRegistry
    models: LanguageModels
    reading: SessionFactory
    """Read-only: the pipeline has no way to change a record."""
    drafter: Drafter
    choose: Prompt = field(default_factory=lambda: read_prompt("assistant_choose.v4"))
    word: Prompt = field(default_factory=lambda: read_prompt("assistant_answer.v3"))

    async def answer(
        self, user: CurrentUser, message: NewMessage, on_step: OnStep
    ) -> tuple[Turn, Outcome]:
        on_step(Step.UNDERSTAND)
        async with self.reading() as session:
            turn = await load_turn(session, self.settings, user, message)
        try:
            choice = await self._choose(turn)
        except Rejected:
            outcome = say(wording.NOT_UNDERSTOOD, tongue_of(turn.text))
        else:
            outcome = await self._carry_out(turn, choice, on_step)
        prompts = [self.choose.version, *outcome.prompts]
        return turn, _with_file(turn, replace(outcome, prompts=prompts))

    async def _choose(self, turn: Turn) -> Choice:
        def check(choice: Choice) -> Choice:
            names = {each.ref: each.name for each in turn.playbooks}
            return check_choice(choice, playbooks=names, said=turn.said)

        data = turn.for_model() | {
            "actions_a_playbook_can_prepare": {
                key: self.actions[key].purpose for key in self.actions
            }
        }
        return await write_checked(self.models, Choice, self.choose, data, check)

    async def _carry_out(self, turn: Turn, choice: Choice, on_step: OnStep) -> Outcome:
        if choice.intent in OWNER_INTENTS and turn.user.role is not Role.OWNER:
            return say(wording.OWNER_ONLY, choice.language)
        match choice.intent:
            case Intent.ASK | Intent.EXPLAIN:
                suggestions = _usable(choice.suggestions)
                return Outcome(choice.reply, choice.reply, suggestions=suggestions)
            case Intent.REFUSE:
                line = _REFUSALS[choice.refusal]
                return say(line, choice.language, suggest=_usable(choice.suggestions))
            case Intent.LOOK_UP:
                return await self._look_up(turn, choice, on_step)
            case Intent.DRAFT_PLAYBOOK | Intent.CHANGE_PLAYBOOK:
                on_step(Step.DRAFT)
                return await self._draft(turn, choice)
            case Intent.PLAN_CALLS if turn.file:
                # The people in the file are not saved yet, so nobody can be chosen from it.
                choice = choice.model_copy(update={"intent": Intent.UPLOAD})
        on_step(Step.PREPARE)
        async with self.reading() as session:
            return await Planner(self.settings, self.actions).plan(session, turn, choice)

    async def _look_up(self, turn: Turn, choice: Choice, on_step: OnStep) -> Outcome:
        on_step(Step.LOOK_UP)
        reader = Reader(self.reading, self.settings, self.actions)
        # Side by side, each with a session of its own.
        read = await gather(*(reader.look_up(lookup, turn) for lookup in choice.lookups))
        results = {f"r{number}": result for number, result in enumerate(read, 1)}
        facts = {
            f"{ref}.{name}": fact
            for ref, result in results.items()
            for name, fact in result.facts.items()
        }
        if not facts:
            return say(wording.NO_DATA, choice.language, suggest=_usable(choice.suggestions))
        data: JsonObject = {
            "they_wrote": turn.text,
            "language": choice.language,
            "results": [
                {
                    "asked": lookup.model_dump(mode="json"),
                    "facts": {f"{ref}.{key}": fact.seen for key, fact in result.facts.items()},
                }
                for lookup, (ref, result) in zip(choice.lookups, results.items(), strict=True)
            ],
        }

        looked_again = False

        def check(answer: Answer) -> Answer:
            nonlocal looked_again
            about_findings = any(each.tool is Tool.FINDINGS for each in choice.lookups)
            if not answer.is_answered and about_findings and not looked_again:
                looked_again = True
                raise Rejected(
                    [
                        "is_answered: look again. How many chose each is in `choices`, and a "
                        "score is in `average`. Leave it false only if no `question` is about this."
                    ]
                )
            return _checked_answer(answer, turn.text, choice, results, facts)

        on_step(Step.WRITE)
        try:
            answer = await write_checked(self.models, Answer, self.word, data, check)
        except Rejected:
            return _plain_figures(results, facts, choice.language, self.word)
        if not answer.is_answered:
            nothing = say(wording.NO_DATA, choice.language, suggest=_usable(answer.suggestions))
            return replace(nothing, prompts=[self.word.version])
        told_calls = any(lookup.tool is Tool.RECENT_CALLS for lookup in choice.lookups)
        return Outcome(
            f"{fill(answer.reply, facts)}\n\n{_sources(results)}",
            outline(answer.reply),
            cards=[CALLS_CARD] if told_calls else [],
            suggestions=_usable(answer.suggestions),
            prompts=[self.word.version],
        )

    async def _draft(self, turn: Turn, choice: Choice) -> Outcome:
        tongue = choice.language
        playbook: KnownPlaybook | None = None
        current: PlaybookSpec | None = None
        based_on: SeenVersion | None = None
        if choice.intent is Intent.CHANGE_PLAYBOOK:
            try:
                playbook = settle_playbook(turn, choice)
            except Unclear as unclear:
                return unclear.outcome
            async with self.reading() as session:
                newest = (await get_playbook(session, playbook.id)).versions[0]
            current = PlaybookSpec.model_validate(newest.spec)
            based_on = SeenVersion(version=newest.version, revision=newest.revision)
        request = DraftRequest(
            wish=turn.said,
            business_name=turn.business_name,
            taken_keys=[each.key for each in turn.playbooks],
            current=current,
            restore=turn.phones.restore,
        )
        used = [self.drafter.prompt.version]
        try:
            drafted = await self.drafter.draft(request)
        except Rejected as rejected:
            problems = "; ".join(rejected.problems[:3])
            return replace(say(wording.DRAFT_FAILED, tongue, problems=problems), prompts=used)
        spec = drafted.spec
        card = PlaybookDraftCard(
            title=f"{'Change' if playbook else 'Create'} the playbook {spec.name}"[:160],
            spec=spec,
            playbook_id=playbook.id if playbook else None,
            based_on=based_on,
            problems=[
                wording.NOT_POSSIBLE_YET.format(wish=" ".join(wish.split())[:_LONGEST_WISH])
                for wish in drafted.not_possible[:5]
                if wish.strip()
            ],
        )
        ready = say(wording.DRAFTED, tongue, card)
        if not problems_in(question := drafted.ask_the_owner):
            text = f"{ready.text}\n\n{question}"
            ready = replace(ready, text=text, outline=text)
        return replace(ready, prompts=used)


def _with_file(turn: Turn, outcome: Outcome) -> Outcome:
    """An attached file always comes with its import card, whatever else was asked."""
    if turn.file is None or turn.user.role is not Role.OWNER:
        return outcome
    if any(isinstance(card, UploadCard) for card in outcome.cards):
        return outcome
    return replace(outcome, cards=[upload_card(turn.file.kind), *outcome.cards])


def _checked_answer(
    answer: Answer,
    text: str,
    choice: Choice,
    results: Mapping[str, Result],
    facts: Mapping[str, Fact],
) -> Answer:
    named = {
        f"{ref}.list": lookup.tool
        for lookup, ref in zip(choice.lookups, results, strict=True)
        if lookup.name.strip() and f"{ref}.list" in facts
    }
    if not answer.is_answered:
        if Tool.FIND_CONTACT in named.values() and MAY_CALL.search(text):
            raise Rejected(["is_answered: `may_be_called` in the list answers this."])
        return answer
    problems = problems_in(answer.reply, facts)
    if not cites(answer.reply):
        problems.append("It uses no placeholder, so it does not answer from the results.")
    if not problems:
        problems += list_problems(answer.reply, facts, named.keys())
    if in_hindi(outline(answer.reply)) != (choice.language is Tongue.HINDI):
        problems.append(f"The reply is not in {choice.language}.")
    if problems:
        raise Rejected(problems)
    return answer


def _plain_figures(
    results: Mapping[str, Result], facts: Mapping[str, Fact], tongue: Tongue, prompt: Prompt
) -> Outcome:
    heading = wording.PLAIN_FIGURES[tongue]
    lines = [f"{fact.label}: {fact.shown}" for fact in facts.values()]
    return Outcome(
        "\n".join([heading, *lines, "", _sources(results)]), heading, prompts=[prompt.version]
    )


def _sources(results: Mapping[str, Result]) -> str:
    """Written by code, so the period and the label are right even if the reply is not."""
    return "\n".join(dict.fromkeys(f"({result.about})" for result in results.values()))


def _usable(suggestions: Sequence[str]) -> list[str]:
    """Extras, so an unfit one is dropped and not repaired."""
    texts = (" ".join(text.split()) for text in suggestions)
    fit = [text for text in texts if len(text) <= _LONGEST_SUGGESTION and not problems_in(text)]
    return list(dict.fromkeys(fit))[:MAX_SUGGESTIONS]

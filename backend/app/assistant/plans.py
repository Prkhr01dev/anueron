"""Turns a choice into cards. Code finds every record itself and asks when more than one fits."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import ProposalStatus
from app.actions.registry import ActionRegistry
from app.actions.schemas import ProposalFilter, ProposalSummary
from app.actions.service import list_proposals
from app.assistant import wording
from app.assistant.choice import Choice, Intent, Period, read_day
from app.assistant.context import KnownPlaybook, Turn
from app.assistant.lookups import matching_contacts, searchable
from app.assistant.schemas import (
    MAX_SUGGESTIONS,
    ApprovalsCard,
    CallPlanCard,
    Card,
    ExportCard,
    ExportKind,
    Filters,
    InviteCard,
    OpenCard,
    PublishCard,
    ReviewDecision,
    Screen,
    StopContactingCard,
    StopRunCard,
    TestCallCard,
    UploadCard,
)
from app.assistant.wording import Line, Tongue
from app.contacts.schemas import ContactSummary
from app.core.config import Settings
from app.core.roles import Role, StaffRole
from app.core.text import comparable
from app.files.schemas import FileKind
from app.playbooks.models import PlaybookVersion
from app.playbooks.service import get_playbook
from app.runs.schemas import Audience

_LONGEST_NAME = 60
_FILTERS = {
    Screen.TODAY: {"date", "playbook"},
    Screen.APPROVALS: {"date", "playbook", "q"},
    Screen.CALLS: {"date", "playbook", "q"},
    Screen.ORDERS: {"date", "q"},
    Screen.CONTACTS: {"kind", "q"},
    Screen.PRODUCTS: {"q"},
    ExportKind.CALLS: {"date", "playbook", "q"},
    ExportKind.CONTACTS: {"kind", "q"},
    ExportKind.RESULTS: {"date", "playbook"},
}

CALLS_CARD = OpenCard(title="Open Calls", screen=Screen.CALLS, filters=Filters())
_APPROVALS = OpenCard(title="Open Approvals", screen=Screen.APPROVALS, filters=Filters())


@dataclass(frozen=True)
class Outcome:
    text: str
    outline: str
    """The text without what code filled in, which may be a name or a caller's words."""
    cards: Sequence[Card] = ()
    suggestions: Sequence[str] = ()
    prompts: Sequence[str] = ()
    """The versions of the prompts behind it."""


def say(
    line: Line, tongue: Tongue, *cards: Card, suggest: Sequence[str] = (), **shown: object
) -> Outcome:
    text = line[tongue]
    hidden = dict.fromkeys(shown, "…")
    return Outcome(text.format(**shown), text.format(**hidden), cards, suggest[:MAX_SUGGESTIONS])


class Unclear(Exception):
    """Nothing can be prepared until the person answers. Carries what to say."""

    def __init__(self, outcome: Outcome) -> None:
        super().__init__("unclear")
        self.outcome = outcome


@dataclass(frozen=True)
class Planner:
    settings: Settings
    actions: ActionRegistry

    async def plan(self, session: AsyncSession, turn: Turn, choice: Choice) -> Outcome:
        """`session` is read-only."""
        desk = _Desk(session, self.settings, self.actions, turn, choice)
        plans = {
            Intent.PUBLISH_PLAYBOOK: desk.publish,
            Intent.TEST_CALL: desk.test_call,
            Intent.PLAN_CALLS: desk.calls,
            Intent.STOP_RUN: desk.stop_run,
            Intent.UPLOAD: desk.upload,
            Intent.REVIEW_REQUESTS: desk.requests,
            Intent.STOP_CONTACTING: desk.stop_contacting,
            Intent.INVITE: desk.invite,
            Intent.EXPORT: desk.export,
            Intent.OPEN_SCREEN: desk.open_screen,
        }
        try:
            return await plans[choice.intent]()
        except Unclear as unclear:
            return unclear.outcome


@dataclass(frozen=True)
class _Desk:
    session: AsyncSession
    settings: Settings
    actions: ActionRegistry
    turn: Turn
    choice: Choice

    @property
    def tongue(self) -> Tongue:
        return self.choice.language

    def _ask(
        self, line: Line, *cards: Card, suggest: Sequence[str] = (), **shown: object
    ) -> Unclear:
        return Unclear(say(line, self.tongue, *cards, suggest=suggest, **shown))

    async def publish(self) -> Outcome:
        playbook = settle_playbook(self.turn, self.choice)
        latest = await self._newest(playbook)
        if latest.published_at:
            return say(wording.ALREADY_LIVE, self.tongue, playbook=playbook.name)
        return say(wording.PREPARED, self.tongue, _publish_card(playbook, latest))

    async def test_call(self) -> Outcome:
        playbook = settle_playbook(self.turn, self.choice)
        card = TestCallCard(
            title=f"Try {playbook.name} in the browser",
            playbook_id=playbook.id,
            version=(await self._newest(playbook)).version,
        )
        return say(wording.PREPARED, self.tongue, card)

    async def calls(self) -> Outcome:
        callers = [each for each in self.turn.playbooks if each.can_call_out]
        if not callers:
            raise self._ask(wording.NO_CALLING_PLAYBOOK)
        playbook = settle_playbook(self.turn, self.choice, callers)
        if playbook.published_version is None:
            publish = _publish_card(playbook, await self._newest(playbook))
            raise self._ask(wording.PUBLISH_FIRST, publish, playbook=playbook.name)
        audience, who = await self._audience()
        message = self.choice.message.strip()
        card = CallPlanCard(
            title=f"Call {who} with {playbook.name}",
            playbook_id=playbook.id,
            audience=audience,
            message=message or None,
        )
        return say(wording.PREPARED, self.tongue, card)

    async def _audience(self) -> tuple[Audience, str]:
        choice = self.choice
        if choice.left_out:
            raise self._ask(wording.CANNOT_LEAVE_OUT, _contacts_card())
        if choice.people:
            people = await self._people()
            return Audience(contact_ids=[each.id for each in people]), _names(people)
        if kind := choice.kind.kind:
            return Audience(kind=kind), f"every {kind} contact"
        if choice.everyone:
            return Audience(everyone=True), "everyone"
        lines = (wording.EVERYONE, wording.ALL_SHOPS, wording.ALL_CUSTOMERS)
        raise self._ask(wording.WHO_TO_CALL, suggest=[line[self.tongue] for line in lines])

    async def _people(self) -> list[ContactSummary]:
        """One contact for each name, or a question. A name that fits several is never settled."""
        found = {}
        for name in self.choice.people:
            person = await self._person(name)
            found[person.id] = person
        return list(found.values())

    async def _person(self, name: str) -> ContactSummary:
        matches = await matching_contacts(self.session, self.settings, self.turn.phones, name)
        shown = self.turn.phones.restore(searchable(name))
        same = [each for each in matches if comparable(each.name or "") == comparable(name)]
        if len(same) > 1:
            raise self._ask(wording.SAME_NAME, _contacts_card(searchable(name)), name=shown)
        if len(same or matches) == 1:
            return (same or matches)[0]
        if not matches:
            raise self._ask(wording.NOBODY_CALLED, name=shown)
        choices = list(dict.fromkeys(each.name[:80] for each in matches if each.name))
        raise self._ask(wording.WHICH_PERSON, suggest=choices, name=shown)

    async def stop_run(self) -> Outcome:
        runs = self.turn.runs
        if not runs:
            return say(wording.NO_RUN, self.tongue)
        chosen = next((run for run in runs if run.ref == self.choice.run), None)
        said = comparable(" ".join(self.turn.said[-2:]))
        if len(runs) > 1 and not (
            chosen and comparable(f"{chosen.playbook} {chosen.label}") in said
        ):
            labels = [f"{run.playbook}, {run.label}" for run in runs]
            raise self._ask(wording.WHICH_RUN, suggest=labels)
        run = chosen or runs[0]
        card = StopRunCard(title=f"Stop {run.playbook}, started {run.label}", run_id=run.id)
        return say(wording.PREPARED, self.tongue, card)

    async def upload(self) -> Outcome:
        if file := self.turn.file:
            return say(wording.FILE_READ, self.tongue, upload_card(file.kind), rows=file.rows)
        if self.choice.file not in list(FileKind):
            lines = (wording.CONTACTS, wording.PRODUCTS)
            raise self._ask(wording.WHICH_FILE, suggest=[line[self.tongue] for line in lines])
        return say(wording.UPLOAD_HERE, self.tongue, upload_card(FileKind(self.choice.file)))

    async def requests(self) -> Outcome:
        choice = self.choice
        if choice.left_out:
            raise self._ask(wording.CANNOT_LEAVE_OUT, _APPROVALS)
        waiting, has_more = await self._waiting()
        if not waiting:
            return say(wording.NOTHING_WAITING, self.tongue)
        people = await self._people() if choice.people else []
        if people:
            # By ID: a contact without a name would also match every unknown caller.
            chosen = {each.id for each in people}
            waiting = [each for each in waiting if each.contact_id in chosen]
            if not waiting:
                raise self._ask(wording.NOTHING_WAITING_FROM, name=_names(people))
        elif not choice.everyone and (theirs := self._named_in_text(waiting)):
            waiting = theirs
        elif not choice.everyone and len(waiting) > 1:
            who = list(dict.fromkeys(each.contact_name for each in waiting))
            raise self._ask(
                wording.WHOSE_REQUESTS,
                suggest=[*who[: MAX_SUGGESTIONS - 1], wording.ALL_OF_THEM[self.tongue]],
            )
        if choice.decision == "none":
            lines = (wording.APPROVE, wording.DECLINE)
            raise self._ask(wording.WHICH_DECISION, suggest=[line[self.tongue] for line in lines])
        return self._review(waiting, ReviewDecision(choice.decision), has_more=has_more)

    def _named_in_text(self, waiting: Sequence[ProposalSummary]) -> list[ProposalSummary]:
        """The model sometimes misses a name that stands in the message in full.

        Two contacts with one name stay a question, and so does the shorter of two names that fit.
        """
        said = f" {comparable(self.turn.text)} "
        names = {comparable(each.contact_name) for each in waiting} - {""}
        written = {name for name in names if f" {name} " in said}
        written = {name for name in written if not any(name in other for other in written - {name})}
        theirs = [each for each in waiting if comparable(each.contact_name) in written]
        return theirs if len({each.contact_id for each in theirs}) == len(written) else []

    async def _waiting(self) -> tuple[list[ProposalSummary], bool]:
        query = ProposalFilter(is_open=True, limit=100)
        page = await list_proposals(self.session, self.actions, query)
        return list(page.items), page.next_before is not None

    def _review(
        self, waiting: Sequence[ProposalSummary], decision: ReviewDecision, *, has_more: bool
    ) -> Outcome:
        """Leaves out what this person cannot decide yet, and says so."""
        is_owner = self.turn.user.role is Role.OWNER
        mine = [each for each in waiting if is_owner or each.approver is StaffRole.MANAGER]
        if not mine:
            return say(wording.OWNER_ONLY, self.tongue)
        clear = [
            each
            for each in mine
            if decision is ReviewDecision.DECLINE or each.status is ProposalStatus.READY
        ]
        if not clear:
            return say(wording.NEEDS_CORRECTION, self.tongue, _APPROVALS)
        verb = decision.capitalize()
        what = f"{len(clear)} requests"
        if len(clear) == 1:
            [only] = clear
            what = f"{only.contact_name}: {only.summary or only.action}"
        card = ApprovalsCard(
            title=f"{verb} {what}"[:160],
            proposal_ids=[each.id for each in clear],
            decision=decision,
        )
        notes = [wording.PREPARED]
        if len(clear) < len(waiting):
            notes.append(wording.SOME_LEFT)
        if has_more:
            notes.append(wording.MORE_WAITING)
        text = " ".join(note[self.tongue] for note in notes)
        return Outcome(text, text, [card])

    async def stop_contacting(self) -> Outcome:
        if not self.choice.people:
            raise self._ask(wording.WHO_TO_STOP)
        people = await self._people()
        card = StopContactingCard(
            title=f"Stop all calls and messages to {_names(people)}",
            contact_ids=[each.id for each in people],
        )
        return say(wording.PREPARED, self.tongue, card)

    async def invite(self) -> Outcome:
        if self.choice.role == "none":
            lines = (wording.OWNER, wording.MANAGER)
            raise self._ask(wording.WHICH_ROLE, suggest=[line[self.tongue] for line in lines])
        role = StaffRole(self.choice.role)
        article = "an" if role is StaffRole.OWNER else "a"
        return say(
            wording.PREPARED, self.tongue, InviteCard(title=f"Invite {article} {role}", role=role)
        )

    async def export(self) -> Outcome:
        if self.choice.file not in list(ExportKind):
            lines = (wording.CALLS, wording.CONTACTS, wording.RESULTS)
            raise self._ask(wording.WHICH_EXPORT, suggest=[line[self.tongue] for line in lines])
        kind = ExportKind(self.choice.file)
        filters = self._filters(_FILTERS[kind])
        card = ExportCard(
            title=f"Download {kind} as Excel{self._described(filters)}", kind=kind, filters=filters
        )
        return say(wording.PREPARED, self.tongue, card)

    async def open_screen(self) -> Outcome:
        if self.choice.screen == "none":
            return say(wording.NOT_UNDERSTOOD, self.tongue)
        screen = Screen(self.choice.screen)
        filters = self._filters(_FILTERS[screen])
        card = OpenCard(
            title=f"Open {screen.capitalize()}{self._described(filters)}",
            screen=screen,
            filters=filters,
        )
        return say(wording.OPEN_IT, self.tongue, card)

    def _filters(self, allowed: set[str]) -> Filters:
        playbook = self._referred()
        q = searchable(self.choice.search)
        day = self.turn.today if self.choice.period is Period.TODAY else None
        if self.choice.period is Period.ONE_DAY:
            day = read_day(self.choice.day)
        chosen = {
            "date": day,
            "playbook": playbook.id if playbook else None,
            "kind": self.choice.kind.kind,
            # A list finds people by the last digits only, and a token would find nobody.
            "q": q if q and "[P" not in q else None,
        }
        return Filters.model_validate({key: chosen[key] for key in allowed})

    def _described(self, filters: Filters) -> str:
        """Every filter is in the title, so that one the model chose wrongly can be seen."""
        playbook = self._referred() if filters.playbook else None
        parts = [
            playbook.name if playbook else None,
            f"{filters.date.day} {filters.date:%B %Y}" if filters.date else None,
            f"kind {filters.kind}" if filters.kind else None,
            f"“{filters.q}”" if filters.q else None,
        ]
        shown = ", ".join(part for part in parts if part)
        return f" ({shown})" if shown else ""

    def _referred(self) -> KnownPlaybook | None:
        refs = {each.ref: each for each in self.turn.playbooks}
        return refs.get(self.choice.playbook)

    async def _newest(self, playbook: KnownPlaybook) -> PlaybookVersion:
        return (await get_playbook(self.session, playbook.id)).versions[0]


def settle_playbook(
    turn: Turn, choice: Choice, options: Sequence[KnownPlaybook] | None = None
) -> KnownPlaybook:
    """The one playbook that is meant. The model's pick counts only if the person's own words, or
    the cards just shown, point to that one and no other."""
    options = turn.playbooks if options is None else options
    if not options:
        raise Unclear(say(wording.NO_PLAYBOOK, choice.language))
    if len(options) == 1 and choice.playbook in ("", options[0].ref):
        return options[0]
    said = set(comparable(" ".join(turn.said[-2:])).split())
    shared = {each.ref: len(said & set(comparable(each.name).split())) for each in options}
    most = max(shared.values())
    likely = [each for each in options if shared[each.ref] == most and most]
    if not likely:
        likely = [each for each in options if str(each.id) in turn.discussed]
    if len(likely) == 1 and likely[0].ref == choice.playbook:
        return likely[0]
    names = [each.name for each in (likely if len(likely) > 1 else options)]
    raise Unclear(say(wording.WHICH_PLAYBOOK, choice.language, suggest=names))


def upload_card(kind: FileKind) -> UploadCard:
    return UploadCard(title=f"Check and import {kind}", kind=kind)


def _publish_card(playbook: KnownPlaybook, latest: PlaybookVersion) -> PublishCard:
    return PublishCard(
        title=f"Publish {playbook.name}, version {latest.version}",
        playbook_id=playbook.id,
        version=latest.version,
        revision=latest.revision,
    )


def _contacts_card(q: str | None = None) -> OpenCard:
    return OpenCard(title="Open Contacts", screen=Screen.CONTACTS, filters=Filters(q=q))


def _names(people: Sequence[ContactSummary]) -> str:
    first = (people[0].name or f"the contact ending {people[0].phone_last4}")[:_LONGEST_NAME]
    others = len(people) - 1
    if not others:
        return first
    return f"{first} and {others} {'other' if others == 1 else 'others'}"

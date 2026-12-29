"""Turns a description into a playbook draft (FR-2). It saves nothing: a person does that.

The model fills a shape simpler than `PlaybookSpec`. Code writes what it must not choose: the key,
the business's name, who approves, and which template announces an approval.
"""

import re
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass

from pydantic import ValidationError

from app.actions.registry import ActionRegistry
from app.core.db import JsonObject
from app.core.errors import InvalidInput, describe_validation
from app.core.fields import FieldType
from app.core.language import Language
from app.core.prompts import Prompt
from app.core.roles import StaffRole
from app.core.text import change_text
from app.playbooks.service import check_actions
from app.playbooks.spec import (
    ChoiceField,
    Direction,
    NumberField,
    PlaybookField,
    PlaybookSpec,
    Recipient,
)
from app.sarvam.chat import LanguageModels
from app.sarvam.strict import Rejected, StrictShape, write_checked

NO_ACTION = "nothing"
_LONGEST_NAME = 60


class _Question(StrictShape):
    key: str
    ask: str
    type: FieldType
    required: bool
    options: list[str]
    lowest: float
    highest: float
    then: str


class DraftShape(StrictShape):
    key: str
    name: str
    direction: Direction
    goal: str
    languages: list[Language]
    opening: str
    hand_over_when: list[str]
    questions: list[_Question]
    owner_must_approve: bool
    tell: list[Recipient]
    not_possible: list[str]
    ask_the_owner: str


@dataclass(frozen=True)
class DraftRequest:
    wish: Sequence[str]
    """What the owner wrote, oldest first, without phone numbers."""
    business_name: str
    taken_keys: Collection[str]
    current: PlaybookSpec | None = None
    """The playbook to change. None makes a new one."""
    restore: Callable[[str], str] = str
    """Puts back what was hidden from the model."""


@dataclass(frozen=True)
class Drafted:
    spec: PlaybookSpec
    not_possible: Sequence[str]
    """What was asked for but needs an action that does not exist."""
    ask_the_owner: str


@dataclass(frozen=True)
class Drafter:
    models: LanguageModels
    actions: ActionRegistry
    templates: Mapping[str, str]
    prompt: Prompt

    async def draft(self, request: DraftRequest) -> Drafted:
        """Raises `Rejected` when two attempts were not a valid playbook."""
        data: JsonObject = {
            "owner_wrote": list(request.wish),
            "actions": {
                key: {"does": self.actions[key].purpose, "question_type": self.actions[key].accepts}
                for key in self.actions
            },
            "current_playbook": _shown(request.current) if request.current else None,
        }

        doubted = False

        def check(shape: DraftShape) -> Drafted:
            nonlocal doubted
            shape = self._tidied(shape)
            doubts = [] if doubted else self._doubts(shape)
            doubted = True
            try:
                drafted = self._checked(shape, request)
            except Rejected as rejected:
                # Together, because there is only one more attempt.
                raise Rejected([*rejected.problems, *doubts]) from None
            if doubts:
                raise Rejected(doubts)
            return drafted

        return await write_checked(self.models, DraftShape, self.prompt, data, check)

    def _checked(self, shape: DraftShape, request: DraftRequest) -> Drafted:
        if misfits := self._misfits(shape):
            raise Rejected(misfits)
        raw = change_text(self._raw_spec(shape, request), request.restore)
        try:
            spec = PlaybookSpec.model_validate(raw)
            check_actions(spec, self.actions)
        except ValidationError as error:
            raise Rejected(describe_validation(error.errors()).split("; ")) from None
        except InvalidInput as error:
            raise Rejected([str(error)]) from None
        return Drafted(spec, shape.not_possible, shape.ask_the_owner)

    def _tidied(self, shape: DraftShape) -> DraftShape:
        """Takes away what cannot change the playbook's meaning, so it costs no second attempt."""
        taken = {
            asked.then
            for asked in shape.questions
            if (action := self.actions.get(asked.then)) and action.accepts is asked.type
        }

        def then(asked: _Question) -> str:
            action = self.actions.get(asked.then)
            # Another question already gives this action a value that fits.
            is_spare = action and action.accepts is not asked.type and asked.then in taken
            is_blank = taken and not asked.then.strip()
            return NO_ACTION if is_spare or is_blank else asked.then

        questions = [asked.model_copy(update={"then": then(asked)}) for asked in shape.questions]
        return shape.model_copy(update={"questions": questions})

    def _doubts(self, shape: DraftShape) -> list[str]:
        """A day can mean many things, and the type alone cannot tell a delivery from a callback.
        The model often confuses them (measured on 26 Dec 2026), so it is asked once. Beside no
        other action the day is what the call is about, so there is nothing to doubt."""
        used = [asked for asked in shape.questions if asked.then != NO_ACTION]
        return [
            f"question {asked.key}: {asked.then} means: {action.purpose} If the answer to"
            f' "{asked.ask}" is not for that, use {NO_ACTION}. If it is, keep it as it is.'
            for asked in used
            if len(used) > 1
            and (action := self.actions.get(asked.then))
            and action.accepts is asked.type is FieldType.DATE
        ]

    def _misfits(self, shape: DraftShape) -> list[str]:
        """In the words of the shape: the model has never seen the playbook's own `actions`."""
        return [
            f"question {asked.key}: its type is {asked.type}, but {asked.then} takes its value from"
            f" a question of type {action.accepts}. Ask such a question for it, or use {NO_ACTION}."
            for asked in shape.questions
            if (action := self.actions.get(asked.then)) and action.accepts is not asked.type
        ]

    def _raw_spec(self, shape: DraftShape, request: DraftRequest) -> JsonObject:
        current = request.current
        keys = [
            _slug(asked.key, "_") or f"question_{at}" for at, asked in enumerate(shape.questions)
        ]
        before = {asked.key: asked for asked in current.fields} if current else {}
        actions = [
            {"use": asked.then, "from": key, "approve": _approver(asked.then, shape, current)}
            for key, asked in zip(keys, shape.questions, strict=True)
            if asked.then != NO_ACTION
        ]
        return {
            "key": current.key if current else _free_key(shape, request.taken_keys),
            "name": shape.name,
            "business_name": current.business_name if current else spoken(request.business_name),
            "direction": shape.direction,
            "goal": shape.goal,
            "languages": shape.languages,
            "opening": shape.opening,
            "hand_over_when": shape.hand_over_when,
            "fields": [
                _raw_field(key, asked, before.get(key))
                for key, asked in zip(keys, shape.questions, strict=True)
            ],
            "actions": actions,
            "notify": self._notices([str(rule["use"]) for rule in actions], shape, current),
        }

    def _notices(
        self, uses: Sequence[str], shape: DraftShape, current: PlaybookSpec | None
    ) -> list[JsonObject]:
        named = {rule.on: rule.template for rule in current.notify} if current else {}
        known = [action for use in uses if (action := self.actions.get(use))]
        return [
            {
                "on": action.emits,
                "to": shape.tell,
                "template": named.get(action.emits)
                or self.templates.get(action.emits, action.emits.replace(".", "_")),
            }
            for action in known
            if shape.tell
        ]


def spoken(business_name: str) -> str:
    """A registered name such as "Sharma & Sons Pvt. Ltd." without what ends a sentence."""
    plain = re.sub(r"[.,:;!?।…]+", " ", business_name)
    return " ".join(plain.split())[:_LONGEST_NAME].strip()


def _approver(use: str, shape: DraftShape, current: PlaybookSpec | None) -> StaffRole:
    """The model can ask for the owner. It can never take the owner's approval away."""
    before = {rule.use: rule.approve for rule in current.actions} if current else {}
    if shape.owner_must_approve or before.get(use) is StaffRole.OWNER:
        return StaffRole.OWNER
    return StaffRole.MANAGER


def _raw_field(key: str, asked: _Question, before: PlaybookField | None) -> JsonObject:
    # Limits that the shape leaves out keep the value that a person may have set.
    kept = before.model_dump(mode="json") if before and before.type is asked.type else {}
    raw = {**kept, "key": key, "ask": asked.ask, "type": asked.type, "required": asked.required}
    if asked.type is FieldType.NUMBER:
        raw |= {"min": asked.lowest, "max": asked.highest}
    elif asked.type is FieldType.CHOICE:
        raw |= {"options": asked.options}
    return raw


def _shown(spec: PlaybookSpec) -> JsonObject:
    """The current playbook in the words of the shape, so the model only has to change it."""
    actions = {rule.source: rule.use for rule in spec.actions}
    return {
        **spec.model_dump(
            mode="json",
            include={"name", "direction", "goal", "languages", "opening", "hand_over_when"},
        ),
        "questions": [
            {
                "key": asked.key,
                "ask": asked.ask,
                "type": asked.type,
                "required": asked.required,
                "options": asked.options if isinstance(asked, ChoiceField) else [],
                "lowest": asked.min if isinstance(asked, NumberField) else 0,
                "highest": asked.max if isinstance(asked, NumberField) else 0,
                "then": actions.get(asked.key, NO_ACTION),
            }
            for asked in spec.fields
        ],
        "tell": sorted({person for rule in spec.notify for person in rule.to}),
    }


def _slug(text: str, separator: str) -> str:
    """Only what a key may hold. Empty when nothing is left, as for a name in Hindi."""
    plain = re.sub(r"[^a-z0-9]+", separator, text.lower()).strip(separator).lstrip("0123456789_-")
    return plain[:40].rstrip(separator) if len(plain) > 1 else ""


def _free_key(shape: DraftShape, taken: Collection[str]) -> str:
    wanted = _slug(shape.key, "-") or _slug(shape.name, "-") or "playbook"
    numbered = (f"{wanted}-{number}" for number in range(2, len(taken) + 3))
    return next(key for key in (wanted, *numbered) if key not in taken)

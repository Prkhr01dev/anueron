"""Compares one call with its persona card. Pure: no files, no database, no model."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from uuid import UUID

from app.calls.models import CallState
from app.core.fields import FieldType
from app.core.text import comparable
from app.evaluation.inputs import InDays, Line, Persona, Refused
from app.evaluation.saved import SavedCall
from app.evidence.models import FieldValue, ValueStatus
from app.evidence.schemas import LineItem
from app.playbooks.spec import ChoiceField, PlaybookField

_SHAPES: Mapping[FieldType, type | tuple[type, ...]] = {
    FieldType.LINE_ITEMS: list,
    FieldType.DATE: InDays,
    FieldType.NUMBER: (int, float),
    FieldType.CHOICE: str,
    FieldType.TEXT: str,
    FieldType.ADDRESS: str,
}
_FREE = (FieldType.TEXT, FieldType.ADDRESS)


@dataclass
class Score:
    """Counts that can be added up over calls. Every shortfall also has a line in `errors`."""

    given: int = 0
    found: int = 0
    """Verified values for things the person did give, right or wrong."""
    lines: int = 0
    right_lines: int = 0
    invented: int = 0
    verified: list[tuple[UUID, str]] = field(default_factory=list)
    """Each verified value, and where it belongs in words."""
    seconds: list[float] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def __add__(self, other: "Score") -> "Score":
        return Score(
            *(getattr(self, name) + getattr(other, name) for name in self.__dataclass_fields__)
        )


def score(name: str, persona: Persona, call: SavedCall | None) -> Score:
    result = Score()
    if call is None:
        result.errors.append(f"{name}: no call was made")
        return result
    _check_card(name, persona, call)
    if call.seconds_to_proposal is not None:
        result.seconds.append(call.seconds_to_proposal)
    if call.state is not CallState.COMPLETED:
        result.errors.append(f"{name}: the call ended as {_plain(call.state)}")
    for asked in call.spec.fields:
        filled = [
            value
            for value in call.values
            if value.field_key == asked.key and value.value is not None
        ]
        verified = [value for value in filled if value.status is ValueStatus.VERIFIED]
        where = f"{name}, {_plain(asked.key)}"
        result.verified += [(value.id, where) for value in verified]
        fact = persona.facts[asked.key]
        if isinstance(fact, list) or asked.type is FieldType.LINE_ITEMS:
            expected = fact if isinstance(fact, list) else []
            _score_lines(result, where, expected, filled, call.units)
        else:
            _score_answer(result, where, asked, fact, filled, call.called_on)
    return result


def _check_card(name: str, persona: Persona, call: SavedCall) -> None:
    if persona.playbook != call.spec.key:
        raise Refused(f"{name}: its call used the playbook {call.spec.key}.")
    if persona.facts.keys() != {asked.key for asked in call.spec.fields}:
        raise Refused(
            f"{name}: the card must have a fact, or null, for each question it was asked."
        )
    for asked in call.spec.fields:
        fact = persona.facts[asked.key]
        offered = not isinstance(asked, ChoiceField) or fact is None or fact in asked.options
        if not offered or not isinstance(fact, (_SHAPES[asked.type], type(None))):
            raise Refused(f"{name}: the fact for {asked.key} does not fit its question.")


def _score_answer(
    result: Score,
    where: str,
    asked: PlaybookField,
    fact: object,
    filled: Sequence[FieldValue],
    called_on: date,
) -> None:
    if fact is None:
        _invented(result, where, filled)
        return
    result.given += 1
    verified = [value for value in filled if value.status is ValueStatus.VERIFIED]
    if not verified:
        reason = _why(filled)
        result.errors.append(f"{where}: given, but {reason}")
        return
    result.found += 1
    # What a person says freely cannot be compared by a program, so it is only counted.
    expected = fact.on(called_on) if isinstance(fact, InDays) else fact
    if asked.type not in _FREE and verified[0].value != expected:
        result.errors.append(f"{where}: expected {expected}, verified {verified[0].value}")


def _score_lines(
    result: Score,
    where: str,
    expected: Sequence[Line],
    filled: Sequence[FieldValue],
    units: Mapping[str, str],
) -> None:
    if not expected:
        _invented(result, where, filled)
    result.given += len(expected)
    missing = [_line(line.product, line.quantity, line.unit) for line in expected]
    wrong = []
    for value in filled:
        got = _saved_line(value, units)
        is_verified = value.status is ValueStatus.VERIFIED
        result.lines += is_verified
        if got in missing:
            missing.remove(got)
            result.right_lines += is_verified
            if not is_verified:
                result.errors.append(f"{where}: {_words(got)} is right, but {_why([value])}")
        elif expected:
            wrong.append(f"{_words(got)} ({_plain(value.status)})")
    verified = sum(value.status is ValueStatus.VERIFIED for value in filled)
    result.found += min(verified, len(expected))
    if expected and (extra := len(filled) - len(expected)) > 0:
        result.invented += extra
        result.errors.append(f"{where}: {extra} more than the card has")
    result.errors += [f"{where}: expected {_words(line)}, not found" for line in missing]
    result.errors += [f"{where}: found {line}, not on the card" for line in wrong]


def _invented(result: Score, where: str, filled: Sequence[FieldValue]) -> None:
    result.invented += len(filled)
    result.errors += [
        f"{where}: filled ({_plain(value.status)}), though not given" for value in filled
    ]


def _line(product: str, quantity: object, unit: str) -> tuple[str, object, str]:
    return comparable(product), quantity, comparable(unit)


def _saved_line(value: FieldValue, units: Mapping[str, str]) -> tuple[str, object, str]:
    line = LineItem.model_validate(value.value if isinstance(value.value, dict) else {})
    unit = units.get(str(line.item_id), "")
    # Not the spoken name: the report is public, and a mishearing can be somebody's name.
    return _line(line.item or "an unknown product", line.item_quantity, unit)


def _words(line: tuple[str, object, str]) -> str:
    product, quantity, unit = line
    return " ".join(str(part) for part in (quantity, unit, product) if part not in (None, ""))


def _why(filled: Iterable[FieldValue]) -> str:
    reasons = {_plain(f"{value.status}: {value.review_reason}") for value in filled}
    return f"not verified ({', '.join(sorted(reasons))})" if reasons else "nothing was found"


def _plain(key: str) -> str:
    """The report is read by people who never saw our names for things."""
    return key.replace("_", " ")

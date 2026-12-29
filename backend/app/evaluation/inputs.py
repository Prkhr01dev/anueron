"""The files a person writes: what each persona was told to say, and which call was theirs.

Nothing here is guessed or filled in. Anything missing or inconsistent stops the report.
"""

import json
import subprocess
from datetime import date, timedelta
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID

import yaml
from pydantic import Field, FiniteFloat, StringConstraints, TypeAdapter, ValidationError

from app.core.errors import describe_validation
from app.core.schemas import Schema
from app.playbooks.spec import Identifier, PlaybookKey

# Names a card, never a person.
PersonaId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{1,49}$")]
REPORT, RESULTS = "report.md", "report.json"
SPLITS, CALLS, BY_EAR = "splits.json", "calls.json", "by_ear.json"


class Refused(Exception):
    """The report would not be honest. The message says what a person must do."""


class Line(Schema):
    product: Annotated[str, Field(min_length=1)]
    """The name in the catalogue, not the words a person would use."""
    quantity: Annotated[int, Field(ge=1)]
    unit: Annotated[str, Field(min_length=1)]


class InDays(Schema):
    in_days: Annotated[int, Field(ge=0, le=365)]
    """Counted from the day of the call, because a card is written before it."""

    def on(self, called_on: date) -> str:
        return (called_on + timedelta(days=self.in_days)).isoformat()


Fact = Annotated[list[Line], Field(min_length=1)] | InDays | FiniteFloat | str | None


class Persona(Schema):
    playbook: PlaybookKey
    facts: dict[Identifier, Fact]
    """One for every question of the playbook. Null when the card says not to answer it."""


class Splits(Schema):
    tuning: list[PersonaId]
    held_out: Annotated[list[PersonaId], Field(min_length=1)]


class Inputs(Schema):
    splits: Splits
    personas: dict[PersonaId, Persona]
    calls: dict[PersonaId, UUID]
    """Empty until the first test call was made."""
    by_ear: dict[UUID, bool]
    """By value: whether a person who played the clip heard the value in it."""
    changed_cards: list[PersonaId]
    """Held-out cards that were edited after they were first committed."""
    commit: str
    uncommitted: bool


def read_inputs(folder: Path) -> Inputs:
    splits = _json(folder / SPLITS, TypeAdapter(Splits))
    ids = [*splits.tuning, *splits.held_out]
    if len(set(ids)) != len(ids):
        raise Refused(f"{SPLITS}: a persona is listed twice.")
    calls = _calls(folder)
    if unknown := calls.keys() - set(ids):
        raise Refused(f"{CALLS}: not in {SPLITS}: {', '.join(sorted(unknown))}.")
    if len(set(calls.values())) != len(calls):
        raise Refused(f"{CALLS}: two personas share a call.")
    if calls and not calls.keys() & set(splits.held_out):
        raise Refused(f"{CALLS}: no held-out call was made yet, so there is nothing to report.")
    cards = {persona: folder / "personas" / f"{persona}.yaml" for persona in ids}
    _require_frozen(folder, splits, cards)
    by_ear = folder / BY_EAR
    return Inputs(
        splits=splits,
        personas={persona: _card(path) for persona, path in cards.items()},
        calls=calls,
        by_ear=_json(by_ear, TypeAdapter(dict[UUID, bool])) if by_ear.is_file() else {},
        changed_cards=[
            persona for persona in splits.held_out if len(_commits(folder, cards[persona])) > 1
        ],
        commit=_git(folder, "rev-parse", "HEAD").strip(),
        uncommitted=bool(
            _git(folder, "status", "--porcelain", "--", ":/", f":!{REPORT}", f":!{RESULTS}").strip()
        ),
    )


def _calls(folder: Path) -> dict[PersonaId, UUID]:
    """Empty before the first call. Never empty after one was measured."""
    path = folder / CALLS
    calls = _json(path, TypeAdapter(dict[PersonaId, UUID])) if path.is_file() else {}
    if not calls and (folder / RESULTS).exists():
        raise Refused(f"{RESULTS} holds measured calls, but {CALLS} is missing or empty.")
    return calls


def _require_frozen(folder: Path, splits: Splits, cards: dict[str, Path]) -> None:
    """Git is the witness that nobody chose the held-out calls after seeing the results."""
    names = [SPLITS, *(str(path.relative_to(folder)) for path in cards.values())]
    if _git(folder, "status", "--porcelain", "--", *names).strip():
        raise Refused(f"Commit {SPLITS} and every persona card first.")
    commits = _commits(folder, folder / SPLITS)
    if not commits:
        raise Refused(f"Commit {SPLITS} first.")
    try:
        first = Splits.model_validate_json(_git(folder, "show", f"{commits[-1]}:./{SPLITS}"))
    except ValidationError:
        first = None
    if first is None or sorted(first.held_out) != sorted(splits.held_out):
        raise Refused(f"{SPLITS}: the held-out list changed after it was first committed.")


def _commits(folder: Path, path: Path) -> list[str]:
    """Newest first."""
    return _git(folder, "log", "--format=%H", "--", str(path.relative_to(folder))).split()


def _git(folder: Path, *arguments: str) -> str:
    command = ["git", "-C", str(folder), *arguments]
    try:
        # Fixed arguments and checked names, and no shell.
        done = subprocess.run(command, capture_output=True, text=True, check=True)  # noqa: S603
    except (OSError, subprocess.CalledProcessError) as error:
        raise Refused(f"git {arguments[0]} did not work in {folder}.") from error
    return done.stdout


def _json[T](path: Path, shape: TypeAdapter[T]) -> T:
    return _read(path, shape, json.loads)


def _card(path: Path) -> Persona:
    return _read(path, TypeAdapter(Persona), yaml.safe_load)


def _read[T](path: Path, shape: TypeAdapter[T], parse: Any) -> T:  # noqa: ANN401 - either parser
    try:
        return shape.validate_python(parse(path.read_text()))
    except FileNotFoundError:
        raise Refused(f"{path.name} is missing.") from None
    except (json.JSONDecodeError, yaml.YAMLError):
        raise Refused(f"{path.name} cannot be read.") from None
    except ValidationError as error:
        raise Refused(f"{path.name}: {describe_validation(error.errors())}") from None

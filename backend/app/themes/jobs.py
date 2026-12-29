from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from pydantic import Field, StringConstraints

from app.core.deps import SessionFactory
from app.core.external import TryAgainLater
from app.core.ids import new_id
from app.core.logging import log_event
from app.core.prompts import Prompt, read_prompt
from app.core.schemas import Schema
from app.core.transactions import add_first
from app.evidence.phones import without_phone_numbers
from app.jobs.runner import JobKind
from app.playbooks.text import PlainText
from app.sarvam.chat import LanguageModels
from app.sarvam.usage import Purpose
from app.themes import repository
from app.themes.models import Theme
from app.themes.service import GROUP_ANSWERS, MAX_ANSWERS, PROMPT_VERSION

# One answer is no theme, whatever the model says.
_MIN_IN_THEME = 2


class _Theme(Schema):
    # No digits in any script, no line breaks, no web address or markup: a label is plain words.
    label: Annotated[PlainText, StringConstraints(pattern=r"^[^\d\n\r]{2,80}$")]
    answers: Annotated[
        list[Annotated[str, StringConstraints(pattern=r"^a\d{1,3}$")]],
        Field(max_length=MAX_ANSWERS),
    ]


class _Themes(Schema):
    themes: Annotated[list[_Theme], Field(max_length=10)]


@dataclass(frozen=True)
class ThemeJobs:
    sessions: SessionFactory
    models: LanguageModels
    prompt: Prompt = field(default_factory=lambda: read_prompt(PROMPT_VERSION))

    @property
    def kinds(self) -> Mapping[str, JobKind]:
        return {GROUP_ANSWERS: JobKind(self.group, attempts=4, paid=True)}

    async def group(self, grouping_id: UUID) -> None:
        async with self.sessions() as session:
            grouping = await repository.waiting(session, grouping_id)
            answers = await repository.answers_of(session, grouping_id)
        if grouping is None:
            return
        ids = {f"a{place}": answer.id for place, answer in enumerate(answers, start=1)}
        texts = [without_phone_numbers(answer.value) for answer in answers]
        reply = await self.models.write_json(
            _Themes,
            self.prompt.text,
            {
                "question": grouping.question,
                "answers": [
                    {"id": short, "text": text} for short, text in zip(ids, texts, strict=True)
                ],
            },
            Purpose(self.prompt.version),
        )
        themes = _checked(reply.themes, ids)
        async with self.sessions() as session, session.begin():
            saved = await repository.lock_grouping(session, grouping_id)
            if saved is None or saved.grouped_at:
                return  # An answer was deleted meanwhile, and its words may be in a label.
            for label, members in themes:
                theme = Theme(id=new_id(), grouping_id=grouping_id, label=label)
                await add_first(session, theme)
                await repository.assign(session, grouping_id, theme.id, members)
            saved.grouped_at = datetime.now(UTC)
        log_event("answers.grouped", grouping_id=grouping_id, themes=len(themes))


def _checked(themes: Sequence[_Theme], ids: Mapping[str, UUID]) -> list[tuple[str, list[UUID]]]:
    """An answer that does not exist, or is counted twice, makes the whole reply a failure."""
    named = [answer for theme in themes for answer in theme.answers]
    if len(set(named)) != len(named) or not ids.keys() >= set(named):
        raise TryAgainLater("model_bad_answer")
    return [
        (theme.label.strip(), [ids[answer] for answer in theme.answers])
        for theme in themes
        if len(theme.answers) >= _MIN_IN_THEME
    ]

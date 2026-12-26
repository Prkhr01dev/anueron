"""Groups a day's open answers by what they say. The model names IDs and the server counts them."""

from datetime import date
from uuid import UUID, uuid5

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.jobs.queue import enqueue
from app.playbooks.spec import PlaybookSpec, TextField
from app.themes import repository
from app.themes.schemas import QuestionThemes, ThemeCount

GROUP_ANSWERS = "group_answers"
PROMPT_VERSION = "group_answers.v1"
MIN_ANSWERS = 5
# The newest. More would not fit into one answer of the model.
MAX_ANSWERS = 100
_SAME_ANSWERS = UUID("7b1f1d0e-6a0c-4f0a-9d5e-3a0f6f2c9b51")


async def request_themes(
    session: AsyncSession, call_id: UUID, spec: PlaybookSpec, day: date, model: str
) -> None:
    """Joins the transaction that has just verified a call's answers. It never waits for a model."""
    questions = [asked for asked in spec.fields if isinstance(asked, TextField)]
    if not questions:
        return
    playbook_id = await repository.lock_playbook_of(session, call_id)
    for asked in questions:
        answers = await repository.newest_answers(session, playbook_id, asked.key, day, MAX_ANSWERS)
        if len(answers) < MIN_ANSWERS:
            continue
        exactly_these = " ".join([PROMPT_VERSION, model, *sorted(map(str, answers))])
        grouping_id = await repository.add_grouping(
            session,
            answers,
            id=uuid5(_SAME_ANSWERS, exactly_these),
            playbook_id=playbook_id,
            field_key=asked.key,
            question=asked.ask,
            day=day,
            model=model,
            prompt_version=PROMPT_VERSION,
        )
        if grouping_id:
            await enqueue(session, GROUP_ANSWERS, grouping_id)


async def themes_on(
    session: AsyncSession, day: date, playbook_id: UUID | None, role: Role
) -> list[QuestionThemes]:
    """What is saved. Nothing is asked for here, so a summary never waits for a model."""
    found = []
    for grouping in await repository.grouped(session, day, playbook_id, role):
        answers = await repository.theme_of_answers(session, grouping.id)
        everything = repository.open_answers(grouping.playbook_id, grouping.field_key, day)
        verified = set(await session.scalars(everything))
        calls: dict[UUID, list[UUID]] = {}
        labels: dict[UUID, str] = {}
        for answer in answers:
            if answer.id:
                labels[answer.id] = answer.label
                calls.setdefault(answer.id, []).append(answer.call_id)
        themes = [
            ThemeCount(label=labels[theme], count=len(ids), call_ids=ids)
            for theme, ids in calls.items()
        ]
        found.append(
            QuestionThemes(
                playbook_id=grouping.playbook_id,
                playbook=grouping.playbook,
                field_key=grouping.field_key,
                question=grouping.question,
                sample_size=len(answers),
                themes=sorted(themes, key=lambda theme: (-theme.count, theme.label)),
                ungrouped_count=len(answers) - sum(theme.count for theme in themes),
                not_read_count=len(verified - {answer.field_value_id for answer in answers}),
            )
        )
    return found

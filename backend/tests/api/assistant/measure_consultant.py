"""`make eval-consultant`: asks the real model the newest 20 questions, once each.

It costs a few rupees and stops at `CAP_PAISE`. Pytest does not collect this file by itself.
"""

import json
import subprocess
from dataclasses import replace
from datetime import datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.assistant.service import Assistant
from app.core.config import REPO_ROOT, Settings
from app.core.schemas import IST
from app.evaluation.consultant import (
    ROUNDS,
    Replies,
    fingerprint,
    questions_file,
    read_questions,
    replies_file,
)
from app.main import create_app
from app.registry import TEMPLATES
from app.sarvam.chat import LanguageModels
from app.sarvam.models import UsageEvent
from app.sarvam.usage import Spending
from tests.api.assistant.conftest import MESSAGES
from tests.api.assistant.consultant_shop import ConsultantShop
from tests.api.conftest import Headers
from tests.fake_sarvam import ACCOUNT

FOLDER = REPO_ROOT / "eval"
CAP_PAISE = 1_500
ROUND = ROUNDS[-1]


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"spend_cap_paise": CAP_PAISE})


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    if settings.sarvam_api_key is None:
        pytest.exit("Set SARVAM_API_KEY in .env first.", returncode=1)
    app = create_app(settings)
    state = app.state
    models = LanguageModels(
        replace(ACCOUNT, speech_key=settings.sarvam_api_key),
        Spending(state.session_factory, settings.spend_caps),
        chat_model=settings.chat_model,
        decision_model=settings.decision_model,
    )
    state.assistant = Assistant(state.session_factory, settings, state.actions, TEMPLATES, models)
    return app


def _git(*arguments: str) -> str:
    command = ["git", "-C", str(FOLDER), *arguments]
    # Fixed arguments, and no shell.
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()  # noqa: S603


def test_ask_every_question_once(
    api: TestClient, owner: Headers, db: DbSession, settings: Settings
) -> None:
    saved = replies_file(FOLDER, ROUND)
    assert not saved.exists(), "This round was asked already. Write a new one."
    changed = _git("status", "--porcelain", "--", questions_file(FOLDER, ROUND).name, ":/backend")
    assert not changed, "Commit the questions and the backend first."
    ConsultantShop(api, owner, db)
    replies: dict[str, str] = {}
    for question in read_questions(FOLDER, ROUND):
        # Each in a chat of its own. What fails stays without a reply and counts as wrong.
        response = api.post(MESSAGES, json={"text": question.text}, headers=owner)
        if response.status_code == 200:
            replies[question.id] = response.json()["text"]
    used = db.scalars(select(UsageEvent)).all()
    result = Replies(
        questions_sha256=fingerprint(FOLDER, ROUND),
        commit=_git("rev-parse", "HEAD"),
        asked_on=datetime.now(IST).date().isoformat(),
        model=settings.chat_model,
        prompts=sorted({each.prompt_version for each in used if each.prompt_version}),
        cost_paise=sum(each.cost_paise for each in used),
        replies=replies,
    )
    text = json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2)
    saved.write_text(text + "\n", encoding="utf-8")

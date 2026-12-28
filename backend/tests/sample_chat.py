"""A stand-in for the assistant's model, for tests and for a local app without Sarvam.

It answers by keyword, so it proves nothing about how well the real model understands people.
A local app: `use_fake_models(create_app(settings), sarvam)` with `sarvam.chat = sample_chat`.
"""

import json
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI

from app.assistant.service import Assistant
from app.registry import TEMPLATES
from app.sarvam.chat import LanguageModels
from app.sarvam.usage import Spending
from tests.fake_sarvam import ACCOUNT, FakeSarvam

Json = dict[str, Any]


def use_fake_models(app: FastAPI, sarvam: FakeSarvam) -> FastAPI:
    state = app.state
    models = LanguageModels(
        ACCOUNT,
        Spending(state.session_factory, state.settings.spend_caps),
        chat_model=state.settings.chat_model,
        decision_model=state.settings.decision_model,
        transport=sarvam.transport,
    )
    state.assistant = Assistant(
        state.session_factory, state.settings, state.actions, TEMPLATES, models
    )
    return app


def choice(intent: str, **changes: object) -> Json:
    """What the model returns for the first step, with everything it does not need left empty."""
    nothing: Json = {
        "language": "english",
        "intent": intent,
        "refusal": "none",
        "reply": "",
        "suggestions": [],
        "lookups": [],
        "playbook": "",
        "run": "",
        "everyone": False,
        "kind": "any",
        "people": [],
        "left_out": [],
        "message": "",
        "decision": "none",
        "screen": "none",
        "file": "none",
        "period": "all_time",
        "day": "",
        "search": "",
        "role": "none",
    }
    assert changes.keys() <= nothing.keys()
    return nothing | changes


def lookup(tool: str, **changes: object) -> Json:
    nothing: Json = {"tool": tool, "playbook": "", "name": "", "period": "all_time", "day": ""}
    assert changes.keys() <= nothing.keys()
    return nothing | changes


def draft(**changes: object) -> Json:
    question = {
        "key": "items",
        "ask": "आपको क्या चाहिए, और कितना?",
        "type": "line_items",
        "required": True,
        "options": [],
        "lowest": 0,
        "highest": 0,
        "then": "create_order",
    }
    return {
        "key": "shop-orders",
        "name": "दुकान के ऑर्डर",
        "direction": "outbound",
        "goal": "दुकान से दोबारा ऑर्डर लेना। डिलीवरी का वादा नहीं करना।",
        "languages": ["hi-IN", "en-IN"],
        "opening": "हम जानना चाहते हैं कि आपको इस हफ़्ते क्या चाहिए।",
        "hand_over_when": ["ग्राहक किसी व्यक्ति से बात करना चाहे"],
        "questions": [question],
        "owner_must_approve": False,
        "tell": ["owner", "contact"],
        "not_possible": [],
        "ask_the_owner": "क्या दुकान से तारीख भी पूछनी है?",
    } | changes


def sent_data(body: Mapping[str, Any]) -> Json:
    """The data part of a request to the chat model."""
    data: Json = json.loads(body["messages"][1]["content"])
    return data


def sample_chat(body: Json) -> Json:
    data = sent_data(body)
    fields = body["response_format"]["json_schema"]["schema"]["properties"]
    if "questions" in fields:
        return draft()
    if "intent" not in fields:
        keys = [key for result in data["results"] for key in result["facts"]]
        return {"is_answered": True, "reply": "Here it is: {{" + keys[0] + "}}.", "suggestions": []}
    text = data["they_wrote"].casefold()
    calling = [each["ref"] for each in data["playbooks"] if each["direction"] != "inbound"]

    def says(*words: str) -> bool:
        return any(word in text for word in words)

    if data["attached_file"]:
        return choice("upload", file=data["attached_file"]["kind"])
    if says("approve", "मंज़ूर"):
        return choice("review_requests", decision="approve", everyone=True)
    if says("how many", "kitn", "कितन"):
        return choice("look_up", lookups=[lookup("call_totals")])
    if calling and says("everyone", "sabko", "सबको"):
        return choice("plan_calls", playbook=calling[0], everyone=True)
    if says("hello", "namaste", "नमस्ते"):
        return choice("explain", reply="Tell me which phone calls you want help with.")
    return choice("draft_playbook")

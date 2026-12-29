import re
from collections.abc import Mapping, Set
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.routing import iter_route_contexts
from fastapi.testclient import TestClient

from app.core.roles import Role
from app.identity.access import undeclared_routes
from tests.api.conftest import VOICE_TOKEN, SignIn

OWNER, MANAGER, DEMO = Role.OWNER, Role.MANAGER, Role.DEMO
ANONYMOUS, VOICE_AGENT = "anonymous", "voice agent"
SIGNED_IN: set[str] = {OWNER, MANAGER, DEMO}
STAFF: set[str] = {OWNER, MANAGER}
EVERYONE = {*SIGNED_IN, ANONYMOUS, VOICE_AGENT}

CONNECT = "/api/v1/browser-calls/{call_id}/sdk/orgs/{org}/workspaces/{workspace}/apps/{agent}/url"
# Admits whoever holds a call's ticket. Its own tests are in `browser_calls`.
WEBSOCKETS = {("WEBSOCKET", "/api/v1/browser-calls/ws")}

# Written out by hand: a changed or new route must be reviewed here.
ALLOWED: Mapping[tuple[str, str], Set[str]] = {
    ("GET", "/api/v1/health"): EVERYONE,
    ("POST", "/api/v1/session"): EVERYONE,
    ("GET", "/api/v1/session"): SIGNED_IN,
    ("DELETE", "/api/v1/session"): SIGNED_IN,
    ("DELETE", "/api/v1/session/all"): STAFF,
    ("PUT", "/api/v1/session/password"): STAFF,
    ("PUT", "/api/v1/session/profile"): STAFF,
    ("PUT", "/api/v1/business"): {OWNER},
    ("POST", "/api/v1/sign-up"): EVERYONE,
    ("GET", "/api/v1/sign-up/business"): EVERYONE,
    ("GET", "/api/v1/contact"): EVERYONE,
    ("GET", "/api/v1/plan"): STAFF,
    ("POST", "/api/v1/sign-up/business"): EVERYONE,
    # Admits only the token of a link from the command line. Its tests are in `test_password_reset`.
    ("POST", "/api/v1/password-reset"): EVERYONE,
    ("POST", "/api/v1/invitations"): {OWNER},
    ("GET", "/api/v1/invitations"): {OWNER},
    ("DELETE", "/api/v1/invitations/{invitation_id}"): {OWNER},
    ("GET", "/api/v1/users"): {OWNER},
    ("PATCH", "/api/v1/users/{user_id}"): {OWNER},
    ("GET", "/api/v1/assistant/messages"): STAFF,
    ("POST", "/api/v1/assistant/messages"): STAFF,
    ("GET", "/api/v1/assistant/progress"): STAFF,
    ("GET", "/api/v1/assistant/chats"): STAFF,
    ("DELETE", "/api/v1/assistant/chats/{chat_id}"): STAFF,
    ("GET", "/api/v1/playbooks"): STAFF,
    ("GET", "/api/v1/playbooks/{playbook_id}"): STAFF,
    ("POST", "/api/v1/playbooks"): {OWNER},
    ("PUT", "/api/v1/playbooks/{playbook_id}/draft"): {OWNER},
    ("POST", "/api/v1/playbooks/{playbook_id}/publish"): {OWNER},
    ("GET", "/api/v1/contacts"): STAFF,
    ("GET", "/api/v1/contacts/export.xlsx"): STAFF,
    ("POST", "/api/v1/contacts/import"): {OWNER},
    ("POST", "/api/v1/contacts/import/rows"): {OWNER},
    ("PUT", "/api/v1/contacts/{contact_id}/name"): STAFF,
    ("POST", "/api/v1/contacts/{contact_id}/suppress"): STAFF,
    ("GET", "/api/v1/contacts/{contact_id}/opt-outs"): STAFF,
    ("GET", "/api/v1/contacts/{contact_id}/erasure"): {OWNER},
    ("POST", "/api/v1/contacts/{contact_id}/erasure"): {OWNER},
    ("GET", "/api/v1/products"): STAFF,
    ("POST", "/api/v1/products/import"): {OWNER},
    ("POST", "/api/v1/products/import/rows"): {OWNER},
    ("POST", "/api/v1/files/read"): {OWNER},
    ("GET", "/api/v1/products/{product_id}/movements"): STAFF,
    ("GET", "/api/v1/products/{product_id}/waiting"): STAFF,
    ("GET", "/api/v1/products/{product_id}/waiting/people"): STAFF,
    ("POST", "/api/v1/products/{product_id}/stock"): STAFF,
    ("PUT", "/api/v1/products/{product_id}/price"): {OWNER},
    ("GET", "/api/v1/proposals"): STAFF,
    ("GET", "/api/v1/proposals/open"): STAFF,
    ("GET", "/api/v1/proposals/days"): STAFF,
    ("GET", "/api/v1/proposals/{proposal_id}"): STAFF,
    ("PUT", "/api/v1/proposals/{proposal_id}"): STAFF,
    ("POST", "/api/v1/proposals/{proposal_id}/approve"): STAFF,
    ("POST", "/api/v1/proposals/{proposal_id}/decline"): STAFF,
    ("GET", "/api/v1/orders"): STAFF,
    ("GET", "/api/v1/orders/open"): STAFF,
    ("GET", "/api/v1/orders/dispatch-suggestions"): STAFF,
    ("GET", "/api/v1/orders/{order_id}"): STAFF,
    ("POST", "/api/v1/orders/{order_id}/steps"): STAFF,
    ("PUT", "/api/v1/orders/{order_id}/dispatch"): STAFF,
    ("POST", "/api/v1/orders/{order_id}/bills"): STAFF,
    ("GET", "/api/v1/bills/last-seller"): STAFF,
    ("GET", "/api/v1/bills/{bill_id}"): STAFF,
    ("POST", "/api/v1/voice/products/lookup"): {VOICE_AGENT},
    # Only Meta, with its verify token or its signature. Its tests are in `notifications`.
    ("GET", "/api/v1/webhooks/whatsapp"): set(),
    ("POST", "/api/v1/webhooks/whatsapp"): set(),
    ("GET", "/api/v1/browser-calls"): STAFF,
    ("POST", "/api/v1/browser-calls"): STAFF,
    ("GET", CONNECT): STAFF,
    ("GET", "/api/v1/calls"): STAFF,
    ("GET", "/api/v1/calls/export.xlsx"): STAFF,
    ("GET", "/api/v1/calls/{call_id}"): STAFF,
    ("GET", "/api/v1/calls/{call_id}/recording"): {OWNER},
    ("GET", "/api/v1/calls/{call_id}/opt-out/clip"): STAFF,
    ("GET", "/api/v1/values/{value_id}/evidence"): SIGNED_IN,
    ("GET", "/api/v1/values/{value_id}/clip"): SIGNED_IN,
    ("POST", "/api/v1/voice/on-start"): {VOICE_AGENT},
    ("GET", "/api/v1/phone-lines"): {OWNER},
    ("PUT", "/api/v1/phone-lines"): {OWNER},
    ("DELETE", "/api/v1/phone-lines/{line_id}"): {OWNER},
    ("PUT", "/api/v1/phone-lines/{line_id}/manager"): {OWNER},
    ("PUT", "/api/v1/phone-lines/{line_id}/playbook"): {OWNER},
    # Admits only a signed delivery. Its own tests are in `test_incoming_calls`.
    ("POST", "/api/v1/webhooks/sarvam/calls"): set(),
    # Admits only the nonce of a call we made. Its tests are in `runs`.
    ("POST", "/api/v1/webhooks/sarvam/outbound-calls"): set(),
    ("POST", "/api/v1/runs/preview"): {OWNER},
    ("POST", "/api/v1/runs"): {OWNER},
    ("GET", "/api/v1/runs"): STAFF,
    ("GET", "/api/v1/runs/{run_id}"): STAFF,
    ("GET", "/api/v1/runs/{run_id}/people"): STAFF,
    ("POST", "/api/v1/runs/{run_id}/stop"): STAFF,
    ("GET", "/api/v1/calls/{call_id}/public-demo"): {OWNER},
    ("PUT", "/api/v1/calls/{call_id}/public-demo"): {OWNER},
    ("DELETE", "/api/v1/calls/{call_id}/public-demo"): {OWNER},
    # Admits only the key of the private link. Its tests are in `test_demo`.
    ("POST", "/api/v1/demo/visit"): EVERYONE,
    ("GET", "/api/v1/demo/calls"): EVERYONE,
    ("GET", "/api/v1/demo/calls/{call_id}"): EVERYONE,
    ("GET", "/api/v1/demo/values/{value_id}/clip"): EVERYONE,
    ("GET", "/api/v1/quotes"): STAFF,
    ("GET", "/api/v1/results"): SIGNED_IN,
    ("GET", "/api/v1/results/export.xlsx"): STAFF,
    ("GET", "/api/v1/summary"): SIGNED_IN,
    ("GET", "/api/v1/analytics"): STAFF,
    ("GET", "/api/v1/analytics/attention"): STAFF,
    ("GET", "/api/v1/analytics/findings"): STAFF,
    ("GET", "/api/v1/analytics/people"): STAFF,
    ("GET", "/api/v1/analytics/products"): STAFF,
    ("GET", "/api/v1/analytics/quality"): STAFF,
    ("GET", "/api/v1/accuracy"): STAFF,
}


def test_every_route_is_declared_and_reviewed(app: FastAPI) -> None:
    routes = {
        (method, route.path)
        for route in iter_route_contexts(app.routes)
        for method in route.methods or {"WEBSOCKET"}
    }
    assert routes == set(ALLOWED) | WEBSOCKETS
    assert list(undeclared_routes(app)) == []


def test_an_undeclared_route_is_found(app: FastAPI) -> None:
    app.add_api_route("/open", lambda: None)
    app.mount("/files", FastAPI())
    app.add_api_websocket_route("/listen", lambda: None)
    assert len(list(undeclared_routes(app))) == 3


@pytest.mark.parametrize("caller", [OWNER, MANAGER, DEMO, ANONYMOUS, VOICE_AGENT])
def test_each_route_admits_only_its_callers(api: TestClient, sign_in: SignIn, caller: str) -> None:
    for (method, path), allowed in ALLOWED.items():
        headers = {"Authorization": f"Bearer {VOICE_TOKEN}"} if caller == VOICE_AGENT else {}
        if caller in SIGNED_IN:
            # A new session each time, because some of these routes end it.
            headers = sign_in(Role(caller))
        response = api.request(method, re.sub(r"{\w+}", str(uuid4()), path), headers=headers)
        # 401 also answers a signed-in person who calls the voice agent's route without its token.
        refused = response.status_code in {401, 403}
        assert refused == (caller not in allowed), (method, path, response.status_code)

"""How every route says who may call it. An undeclared route stops the app from starting."""

import hmac
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, Request
from fastapi.routing import iter_route_contexts

from app.core.deps import SessionFactoryDep, SettingsDep
from app.core.errors import Forbidden, Unauthenticated
from app.core.roles import Role
from app.core.tenancy import acting_for
from app.identity import service
from app.identity.schemas import CurrentUser

SESSION_COOKIE = "anueron_session"
_rules: set[Callable[..., Any]] = set()


class Access:
    def __init__(self, *roles: Role) -> None:
        self.roles = roles

    async def __call__(
        self, request: Request, sessions: SessionFactoryDep
    ) -> AsyncIterator[CurrentUser]:
        """The rest of the request works for this person's business."""
        # Uses its own short session, so the service can open the request's only transaction.
        token = request.cookies.get(SESSION_COOKIE, "")
        async with sessions() as session:
            signed_in = await service.user_for_token(session, token)
        if signed_in is None:
            raise Unauthenticated("Sign in to continue.")
        user, business = signed_in
        if user.role not in self.roles:
            raise Forbidden("Your role does not allow this. Ask an owner to do it.")
        with acting_for(business.id):
            yield CurrentUser(
                id=user.id,
                email=user.email,
                name=user.name,
                role=user.role,
                business_name=business.name,
            )


def access_rule[Rule: Callable[..., Any]](rule: Rule) -> Rule:
    """Marks a dependency that decides who may enter without a signed-in role."""
    _rules.add(rule)
    return rule


@access_rule
async def public() -> None:
    """Declares a route that anyone may call."""


@access_rule
async def voice_agent(settings: SettingsDep, authorization: Annotated[str, Header()] = "") -> None:
    """Admits only Sarvam's agent, which can look products up and nothing else (SECURITY A6)."""
    scheme, _, token = authorization.partition(" ")
    expected = settings.voice_tool_token
    if (
        expected is None
        or scheme.lower() != "bearer"
        or not hmac.compare_digest(token.encode(), expected.get_secret_value().encode())
    ):
        raise Unauthenticated("A valid voice agent token is required.")


Owner = Annotated[CurrentUser, Depends(Access(Role.OWNER))]
# Excludes the demo login. Visitors share it, so none may change its password or sign others out.
Staff = Annotated[CurrentUser, Depends(Access(Role.OWNER, Role.MANAGER))]
SignedIn = Annotated[CurrentUser, Depends(Access(*Role))]


def undeclared_routes(app: FastAPI) -> Iterator[str]:
    for route in iter_route_contexts(app.routes):
        dependant = getattr(route, "dependant", None)
        calls = [item.call for item in dependant.dependencies] if dependant else []
        if not any(isinstance(call, Access) or call in _rules for call in calls):
            yield f"{route.methods} {route.path}"

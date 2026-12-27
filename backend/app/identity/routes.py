from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Cookie, Depends, Response, status

from app.core.deps import SessionDep, SettingsDep
from app.core.errors import Forbidden
from app.core.limits import ClientIp, LimitsDep
from app.core.paging import AnyRow, CountedPage, CountedSlice, PageQuery
from app.identity import accounts, businesses, resets, service
from app.identity.access import SESSION_COOKIE, Owner, SignedIn, Staff, public
from app.identity.models import User
from app.identity.schemas import (
    BusinessChange,
    BusinessSignUp,
    Credentials,
    CurrentUser,
    InvitationDetail,
    IssuedInvitation,
    NewBusiness,
    NewInvitation,
    NewPasswordByLink,
    PasswordChange,
    ProfileChange,
    SignUp,
    UserChange,
    UserDetail,
)

router = APIRouter(tags=["accounts"])
SessionToken = Annotated[str, Cookie(alias=SESSION_COOKIE)]
NO_CONTENT = status.HTTP_204_NO_CONTENT


def limit_logins(ip: ClientIp, limits: LimitsDep) -> None:
    limits.login_by_ip.hit(ip)


def limit_sign_ups(ip: ClientIp, limits: LimitsDep) -> None:
    limits.sign_up_by_ip.hit(ip)


def limit_password_resets(ip: ClientIp, limits: LimitsDep) -> None:
    limits.password_reset_by_ip.hit(ip)


@router.post(
    "/session", status_code=NO_CONTENT, dependencies=[Depends(public), Depends(limit_logins)]
)
async def log_in(
    credentials: Credentials, response: Response, session: SessionDep, limits: LimitsDep
) -> None:
    limits.login_by_email.hit(credentials.email)
    _set_cookie(response, await service.log_in(session, credentials))


@router.post(
    "/sign-up", status_code=NO_CONTENT, dependencies=[Depends(public), Depends(limit_sign_ups)]
)
async def sign_up(request: SignUp, response: Response, session: SessionDep) -> None:
    _set_cookie(response, await accounts.sign_up(session, request))


@router.get("/sign-up/business", dependencies=[Depends(public)])
async def business_sign_up(settings: SettingsDep) -> BusinessSignUp:
    return BusinessSignUp(is_open=settings.sign_up_enabled)


@router.post(
    "/sign-up/business",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(public), Depends(limit_sign_ups)],
)
async def sign_up_business(
    request: NewBusiness,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    ip: ClientIp,
    limits: LimitsDep,
) -> CurrentUser:
    if not settings.sign_up_enabled:
        raise Forbidden("Sign-up is closed. Ask for an invitation.")
    limits.new_business_by_ip.hit(ip)
    token, user = await businesses.sign_up(session, request)
    _set_cookie(response, token)
    return user


@router.get("/session")
async def current_user(user: SignedIn) -> CurrentUser:
    return user


@router.put("/session/profile", status_code=NO_CONTENT)
async def change_profile(change: ProfileChange, user: Staff, session: SessionDep) -> None:
    """Always one's own: the request cannot name anyone else."""
    await service.change_name(session, user.id, change.name)


@router.put("/business", status_code=NO_CONTENT)
async def rename_business(change: BusinessChange, owner: Owner, session: SessionDep) -> None:
    """Always one's own business, which the session decides."""
    await businesses.rename(session, change.name, owner.id)


@router.delete("/session", status_code=NO_CONTENT)
async def log_out(
    _: SignedIn, token: SessionToken, response: Response, session: SessionDep
) -> None:
    await service.log_out(session, token)
    _clear_cookie(response)


@router.delete("/session/all", status_code=NO_CONTENT)
async def log_out_everywhere(user: Staff, response: Response, session: SessionDep) -> None:
    await service.log_out_everywhere(session, user.id)
    _clear_cookie(response)


@router.put("/session/password", status_code=NO_CONTENT)
async def change_password(
    change: PasswordChange,
    user: Staff,
    token: SessionToken,
    session: SessionDep,
    limits: LimitsDep,
) -> None:
    limits.password_change_by_email.hit(user.email)
    await service.change_password(session, user, token, change)


# The link comes from the operator's command line. No route creates one, not even for an owner.
@router.post(
    "/password-reset",
    status_code=NO_CONTENT,
    dependencies=[Depends(public), Depends(limit_password_resets)],
)
async def reset_password(
    request: NewPasswordByLink, response: Response, session: SessionDep
) -> None:
    _set_cookie(response, await resets.reset_password(session, request))


@router.post("/invitations", status_code=status.HTTP_201_CREATED)
async def invite(
    invitation: NewInvitation, owner: Owner, session: SessionDep, settings: SettingsDep
) -> IssuedInvitation:
    return await accounts.invite(session, settings.app_origin, invitation, owner.id)


@router.get("/invitations", response_model=CountedPage[InvitationDetail])
async def list_invitations(_: Owner, session: SessionDep, page: PageQuery) -> CountedSlice[AnyRow]:
    return await accounts.list_invitations(session, page)


@router.delete("/invitations/{invitation_id}", status_code=NO_CONTENT)
async def revoke_invitation(invitation_id: UUID, owner: Owner, session: SessionDep) -> None:
    await accounts.revoke_invitation(session, invitation_id, owner.id)


@router.get("/users", response_model=CountedPage[UserDetail])
async def list_users(_: Owner, session: SessionDep, page: PageQuery) -> CountedSlice[AnyRow]:
    return await accounts.list_users(session, page)


@router.patch("/users/{user_id}", response_model=UserDetail)
async def change_user(user_id: UUID, change: UserChange, owner: Owner, session: SessionDep) -> User:
    return await accounts.change_user(session, user_id, change, owner.id)


def _set_cookie(response: Response, token: str) -> None:
    max_age = int(service.SESSION_LIFETIME.total_seconds())
    response.set_cookie(
        SESSION_COOKIE, token, max_age=max_age, httponly=True, secure=True, samesite="lax"
    )


def _clear_cookie(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, httponly=True, secure=True, samesite="lax")

from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, Field, SecretStr, StringConstraints

from app.core.roles import Role, StaffRole
from app.core.schemas import Schema, UtcDatetime
from app.core.text import OneLine

Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[!-?A-~]+@[!-?A-~]+$"
    ),
]


def _encodable(password: SecretStr) -> SecretStr:
    """JSON can carry half of a surrogate pair, which has no bytes to hash."""
    try:
        password.get_secret_value().encode()
    except UnicodeEncodeError:
        raise ValueError("contains an invalid character") from None
    return password


def _hard_to_guess(password: SecretStr) -> SecretStr:
    value = password.get_secret_value().lower()
    if "anueron" in value:
        raise ValueError("must not contain the product name")
    if len(set(value)) < 5:
        raise ValueError("must use at least 5 different characters")
    return password


# The cap bounds how much work one request can ask of the password hash.
Password = Annotated[SecretStr, Field(max_length=128), AfterValidator(_encodable)]
NewPassword = Annotated[Password, Field(min_length=12), AfterValidator(_hard_to_guess)]


class Credentials(Schema):
    email: Email
    password: Password


BusinessName = Annotated[OneLine, StringConstraints(max_length=100)]


class NewBusiness(Schema):
    business_name: BusinessName
    email: Email
    password: NewPassword


class BusinessSignUp(Schema):
    is_open: bool


class SignUp(Schema):
    token: Annotated[SecretStr, Field(max_length=100)]
    password: NewPassword


class NewPasswordByLink(Schema):
    token: Annotated[SecretStr, Field(max_length=100)]
    password: NewPassword


class PasswordChange(Schema):
    current_password: Password
    new_password: NewPassword


class CurrentUser(Schema):
    id: UUID
    email: str
    name: str | None
    role: Role
    business_name: str


class ProfileChange(Schema):
    name: Annotated[OneLine, StringConstraints(max_length=80)] | None
    """Null takes the name away."""


class BusinessChange(Schema):
    name: BusinessName


class NewInvitation(Schema):
    email: Email
    role: StaffRole


class InvitationDetail(Schema):
    id: UUID
    email: str
    role: Role
    expires_at: UtcDatetime


class IssuedInvitation(InvitationDetail):
    link: str


class UserDetail(Schema):
    id: UUID
    email: str
    name: str | None
    role: Role
    is_active: bool


class UserChange(Schema):
    role: StaffRole | None = None
    is_active: bool | None = None

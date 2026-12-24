from enum import StrEnum


class Role(StrEnum):
    OWNER = "owner"
    MANAGER = "manager"
    DEMO = "demo"


class StaffRole(StrEnum):
    """Roles a person can be given or asked to approve with. Demo is left out on purpose."""

    OWNER = Role.OWNER
    MANAGER = Role.MANAGER

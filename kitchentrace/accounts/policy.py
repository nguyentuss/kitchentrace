"""The one table that decides each permission."""

from collections.abc import Mapping
from enum import StrEnum

from kitchentrace.accounts.models import Role


class Permission(StrEnum):
    RECORD = "RECORD"
    INVESTIGATE = "INVESTIGATE"
    ADMINISTER = "ADMINISTER"


# Each role has the permissions of the role above it in the table, and one more.
POLICY: Mapping[Permission, frozenset[Role]] = {
    Permission.RECORD: frozenset({Role.STAFF, Role.MANAGER, Role.ADMIN}),
    Permission.INVESTIGATE: frozenset({Role.MANAGER, Role.ADMIN}),
    Permission.ADMINISTER: frozenset({Role.ADMIN}),
}


def allows(role: str, permission: Permission) -> bool:
    return role in POLICY[permission]

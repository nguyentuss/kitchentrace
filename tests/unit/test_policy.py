from kitchentrace.accounts.models import Role
from kitchentrace.accounts.policy import Permission, allows

# Each role adds one permission to the role before it.
TABLE = {
    Role.STAFF: {Permission.RECORD},
    Role.MANAGER: {Permission.RECORD, Permission.INVESTIGATE},
    Role.ADMIN: {Permission.RECORD, Permission.INVESTIGATE, Permission.ADMINISTER},
}


def test_policy_equals_the_design_table():
    assert {r: {p for p in Permission if allows(r, p)} for r in Role} == TABLE

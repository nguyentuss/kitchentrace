from django.http import HttpRequest

from kitchentrace.accounts.policy import Permission, allows


def permissions(request: HttpRequest) -> dict[str, dict[str, bool]]:
    """The permissions of the user, so a template shows only the links the role opens."""
    user = request.user
    if not user.is_authenticated:
        return {"can": {}}
    return {"can": {p.value: allows(user.role, p) for p in Permission}}

"""One row for each URL name: the arguments, the access, and the methods."""

from dataclasses import dataclass
from typing import Literal

from kitchentrace.accounts.policy import Permission

NONE = "NONE"
LOGIN = "LOGIN"
Access = Permission | Literal["NONE", "LOGIN"]


@dataclass(frozen=True)
class Route:
    name: str
    access: Access
    methods: tuple[str, ...] = ("GET",)
    arg: str | None = None


RECORD, INVESTIGATE = Permission.RECORD, Permission.INVESTIGATE

ROUTES = (
    Route("login", NONE),
    Route("logout", NONE, ("POST",)),
    Route("password_change", LOGIN, ("GET", "POST")),
    Route("password_change_done", LOGIN),
    Route("home", LOGIN),
    Route("delivery_list", RECORD),
    Route("delivery_new", RECORD, ("GET", "POST")),
    Route("batch_list", RECORD),
    Route("batch_new", RECORD, ("GET", "POST")),
    Route("serving_list", RECORD),
    Route("serving_new", RECORD, ("GET", "POST")),
    Route("lot_list", RECORD),
    Route("incident_new", RECORD, ("GET", "POST")),
    Route("trace_lot", INVESTIGATE, arg="lot"),
    Route("trace_serving", INVESTIGATE, arg="serving"),
    Route("incident_list", INVESTIGATE),
    Route("incident_detail", INVESTIGATE, arg="incident"),
    Route("incident_close", INVESTIGATE, ("POST",), "incident"),
    Route("hold_new", INVESTIGATE, ("POST",), "incident"),
    Route("hold_end", INVESTIGATE, ("POST",), "hold"),
)

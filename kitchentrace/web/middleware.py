import ipaddress
from collections.abc import Callable

from django.db import InterfaceError, OperationalError, connection
from django.http import HttpRequest, HttpResponse
from django.http.response import HttpResponseBase


def client_address(request: HttpRequest) -> str | None:
    """Returns the address that the one trusted proxy appends to `X-Forwarded-For`, else `REMOTE_ADDR`."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").rsplit(",", 1)[-1].strip()
    try:
        address = str(ipaddress.ip_address(forwarded))
    except ValueError:
        return request.META.get("REMOTE_ADDR")
    # The inet column of PostgreSQL takes no IPv6 zone id, as in fe80::1%eth0.
    return request.META.get("REMOTE_ADDR") if "%" in address else address


class HealthCheckMiddleware:
    """Answers GET /healthz before the host test and the HTTPS redirect."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        if request.method == "GET" and request.path == "/healthz":
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1")
            except (OperationalError, InterfaceError):
                return HttpResponse("database error", status=503, content_type="text/plain")
            return HttpResponse("ok", content_type="text/plain")
        return self.get_response(request)

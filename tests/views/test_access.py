import pytest
from django.urls import reverse

from kitchentrace.accounts.models import Role
from kitchentrace.accounts.policy import Permission, allows
from kitchentrace.web import urls as web_urls
from tests.factories import UserFactory
from tests.views.routes import LOGIN, NONE, ROUTES, Route


def _url(route: Route, world) -> str:
    args = [getattr(world, route.arg).pk] if route.arg else []
    return reverse(route.name, args=args)


def _send(client, route: Route, world):
    url = _url(route, world)
    return client.post(url) if route.methods[0] == "POST" else client.get(url)


def _open_to(role: Role, route: Route) -> bool:
    if route.access in (NONE, LOGIN):
        return True
    return allows(role, Permission(route.access))


def test_each_url_name_has_one_row():
    assert sorted(r.name for r in ROUTES) == sorted(p.name for p in web_urls.urlpatterns)


@pytest.mark.parametrize("route", ROUTES, ids=lambda r: r.name)
@pytest.mark.parametrize("role", list(Role))
def test_each_role_gets_the_page_or_403(client, world, route, role):
    client.force_login(UserFactory(role=role))
    response = _send(client, route, world)
    if _open_to(role, route):
        assert response.status_code in (200, 302)
    else:
        assert response.status_code == 403


@pytest.mark.parametrize("route", [r for r in ROUTES if r.access != NONE], ids=lambda r: r.name)
def test_visitor_is_sent_to_the_login_page(client, world, route):
    response = _send(client, route, world)
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


@pytest.mark.parametrize(
    "route", [r for r in ROUTES if r.methods == ("POST",)], ids=lambda r: r.name
)
def test_post_only_route_refuses_get(client, world, route):
    client.force_login(UserFactory(role=Role.MANAGER))
    assert client.get(_url(route, world)).status_code == 405


def test_403_page_is_vietnamese(client_for, staff):
    response = client_for(staff).get(reverse("incident_list"))
    assert "Không có quyền" in response.content.decode()

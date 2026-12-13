from datetime import timedelta

import pytest
from axes.models import AccessAttempt
from django.db.models import F
from django.urls import reverse

from kitchentrace.accounts.models import Role
from kitchentrace.web.middleware import client_address
from tests.factories import PASSWORD, UserFactory


@pytest.fixture
def lockout(settings):
    settings.AXES_ENABLED = True


@pytest.fixture
def prod_lockout(settings, prod):
    for name in dir(prod):
        if name.startswith("AXES_"):
            setattr(settings, name, getattr(prod, name))


def _login(client, user, password=PASSWORD, **extra):
    return client.post(reverse("login"), {"username": user.username, "password": password}, **extra)


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["home", "password_change", "password_change_done"])
def test_anonymous_visitor_is_sent_to_the_login_page(client, name):
    response = client.get(reverse(name))
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


@pytest.mark.django_db
@pytest.mark.parametrize("role", list(Role))
def test_each_role_logs_in_and_sees_the_home_page(client, role):
    user = UserFactory(role=role)
    assert _login(client, user).url == reverse("home")
    html = client.get(reverse("home")).content.decode()
    assert user.get_role_display() in html
    assert (reverse("admin:index") in html) == (role == Role.ADMIN)


@pytest.mark.django_db
def test_logout_ends_the_session(client_for, staff):
    client = client_for(staff)
    assert client.post(reverse("logout")).url == reverse("login")
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
@pytest.mark.parametrize(
    "new_password",
    ["Short1!", "password1234", "48291736450192"],
    ids=["short", "common", "numeric"],
)
def test_weak_passwords_are_refused(new_password, staff, client_for):
    response = client_for(staff).post(
        reverse("password_change"),
        {"old_password": PASSWORD, "new_password1": new_password, "new_password2": new_password},
    )
    assert response.status_code == 200
    assert response.context["form"].errors["new_password2"]
    staff.refresh_from_db()
    assert staff.check_password(PASSWORD)


@pytest.mark.django_db
def test_strong_password_is_accepted(staff, client_for):
    client = client_for(staff)
    new = "Muoi-hai-ky-tu-dai-9"
    response = client.post(
        reverse("password_change"),
        {"old_password": PASSWORD, "new_password1": new, "new_password2": new},
    )
    assert response.url == reverse("password_change_done")
    staff.refresh_from_db()
    assert staff.check_password(new)
    assert client.get(reverse("password_change_done")).status_code == 200


@pytest.mark.django_db
@pytest.mark.usefixtures("lockout")
def test_sixth_login_is_locked_for_15_minutes(client, staff):
    for _ in range(4):
        assert _login(client, staff, "wrong-password").status_code == 200
    _login(client, staff, "wrong-password")
    response = _login(client, staff)
    assert response.status_code == 429
    assert "15 phút" in response.content.decode()
    AccessAttempt.objects.update(attempt_time=F("attempt_time") - timedelta(minutes=16))
    assert _login(client, staff).status_code == 302


@pytest.mark.django_db
@pytest.mark.usefixtures("lockout")
def test_success_resets_the_count(client, staff):
    for _ in range(4):
        _login(client, staff, "wrong-password")
    assert _login(client, staff).status_code == 302
    client.post(reverse("logout"))
    for _ in range(4):
        _login(client, staff, "wrong-password")
    assert _login(client, staff).status_code == 302


@pytest.mark.django_db
@pytest.mark.usefixtures("prod_lockout")
def test_lockout_behind_the_proxy_counts_the_address_that_the_proxy_adds(client, staff):
    a, b = "198.51.100.7", "198.51.100.8"
    for n in range(5):
        _login(client, staff, "wrong-password", headers={"X-Forwarded-For": f"10.0.0.{n}, {a}"})
    assert _login(client, staff, headers={"X-Forwarded-For": f"{b}, {a}"}).status_code == 429
    assert _login(client, staff, headers={"X-Forwarded-For": f"{a}, {b}"}).status_code == 302
    assert _login(client, staff, REMOTE_ADDR=a).status_code == 429


@pytest.mark.parametrize(
    ("forwarded", "expected"),
    [
        ("10.0.0.1, 198.51.100.7", "198.51.100.7"),
        ("198.51.100.7", "198.51.100.7"),
        ("2001:db8::1", "2001:db8::1"),
        ("198.51.100.7,", "203.0.113.9"),
        ("   ", "203.0.113.9"),
        ("198.51.100.7:5678", "203.0.113.9"),
        ("unknown", "203.0.113.9"),
        ("1" * 5000, "203.0.113.9"),
        ("fe80::1%eth0", "203.0.113.9"),
        ("::1%" + "x" * 5000, "203.0.113.9"),
        (None, "203.0.113.9"),
    ],
)
def test_client_address_takes_the_last_forwarded_entry_only_when_it_is_an_address(
    rf, forwarded, expected
):
    headers = {} if forwarded is None else {"X-Forwarded-For": forwarded}
    request = rf.post("/", headers=headers, REMOTE_ADDR="203.0.113.9")
    assert client_address(request) == expected


@pytest.mark.django_db
def test_inactive_user_cannot_log_in(client):
    user = UserFactory(is_active=False)
    response = _login(client, user)
    assert response.status_code == 200
    assert response.context["form"].non_field_errors()
    assert "_auth_user_id" not in client.session

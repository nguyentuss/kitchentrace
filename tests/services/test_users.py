import pytest
from django.contrib import admin
from django.core.management import call_command
from django.urls import reverse

from kitchentrace.accounts.models import Role, User
from kitchentrace.kitchen.models import Location, Supplier
from tests.factories import UserFactory


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("role", "admin"), [(Role.STAFF, False), (Role.MANAGER, False), (Role.ADMIN, True)]
)
def test_role_sets_admin_access(role, admin):
    user = UserFactory(role=role, is_staff=not admin, is_superuser=not admin)
    assert (user.is_staff, user.is_superuser) == (admin, admin)


@pytest.mark.django_db
def test_createsuperuser_makes_an_admin(monkeypatch):
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "Mot-mat-khau-dai-7")
    call_command("createsuperuser", username="owner", email="", interactive=False)
    owner = User.objects.get(username="owner")
    assert (owner.role, owner.is_staff, owner.is_superuser) == (Role.ADMIN, True, True)


@pytest.mark.django_db
def test_admin_site_holds_only_users_suppliers_and_locations(client_for):
    project = {m for m in admin.site._registry if m.__module__.startswith("kitchentrace.")}
    assert project == {User, Supplier, Location}
    owner = UserFactory(role=Role.ADMIN)
    client = client_for(owner)
    assert client.get(reverse("admin:accounts_user_add")).status_code == 200
    change = client.get(reverse("admin:accounts_user_change", args=[owner.pk]))
    assert change.status_code == 200
    change_html = change.content.decode()
    assert 'name="role"' in change_html
    assert 'name="groups"' not in change_html
    assert 'name="user_permissions"' not in change_html
    html = client.get(reverse("admin:index")).content.decode()
    assert "Quản trị KitchenTrace" in html
    assert "Bảng điều khiển" in html
    assert (admin.site.site_header, admin.site.site_title, admin.site.index_title) == (
        "Quản trị KitchenTrace",
        "Quản trị KitchenTrace",
        "Bảng điều khiển",
    )
    for model in project:
        meta = model._meta
        assert reverse(f"admin:{meta.app_label}_{meta.model_name}_changelist") in html
    assert reverse("admin:index") + "auth/" not in html

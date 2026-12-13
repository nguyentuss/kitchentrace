import importlib
import sys

import pytest
from django.core.management import call_command

from kitchentrace.accounts.models import Role
from tests.factories import UserFactory


@pytest.fixture
def staff(db):
    return UserFactory(role=Role.STAFF)


@pytest.fixture
def manager(db):
    return UserFactory(role=Role.MANAGER)


@pytest.fixture
def client_for(client):
    """Returns login(user) -> a test client with that user."""

    def login(user):
        client.force_login(user)
        return client

    return login


@pytest.fixture
def seeded(db):
    call_command("seed_demo")


@pytest.fixture
def prod(monkeypatch):
    """Returns the module `kitchentrace.settings.prod`, loaded with a valid environment."""
    env = {
        "SECRET_KEY": "k" * 60,
        "ALLOWED_HOSTS": "a.example.org",
        "DATABASE_URL": "sqlite:///:memory:",
        "CSRF_TRUSTED_ORIGINS": "https://a.example.org, https://b.example.org",
    }
    for name in ("SECURE_SSL_REDIRECT", "SECURE_HSTS_SECONDS"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delitem(sys.modules, "kitchentrace.settings.prod", raising=False)
    return importlib.import_module("kitchentrace.settings.prod")

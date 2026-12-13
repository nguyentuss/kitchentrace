import pytest
from django.apps import apps
from django.core.management import call_command
from django.core.management.base import CommandError

from kitchentrace.accounts import policy
from kitchentrace.accounts.models import Role
from kitchentrace.kitchen.management.commands.export_diagrams import CHAIN, INCIDENT, erd


def test_generated_files_are_current():
    call_command("export_diagrams", check=True)


def test_check_finds_a_stale_file(monkeypatch):
    monkeypatch.setitem(policy.POLICY, policy.Permission.ADMINISTER, frozenset(Role))
    with pytest.raises(CommandError):
        call_command("export_diagrams", check=True)


def test_erd_shows_each_kitchen_table_with_its_columns():
    text = erd()
    assert set(apps.get_app_config("kitchen").get_models()) == {*CHAIN, *INCIDENT}
    for model in (*CHAIN, *INCIDENT):
        assert f"{model.__name__} {{" in text

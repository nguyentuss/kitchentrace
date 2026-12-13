"""The limits of the design. A change that needs more room raises the number here."""

import re
from pathlib import Path

from django.apps import apps
from django.conf import settings

from kitchentrace.accounts.models import Role
from kitchentrace.accounts.policy import Permission
from kitchentrace.web import urls as web_urls
from tools.render_mermaid import design_documents, mermaid_blocks

TEMPLATES = Path(__file__).resolve().parent.parent.parent / "templates"
DECLARED = re.compile(r"^\s*(?:participant|actor)\s+(\w+)", re.M)
MESSAGE = re.compile(r"^\s*(\w+)\s*--?(?:>>|>|x|\))[+-]?\s*(\w+)\s*:", re.M)


def test_project_has_nine_tables():
    project = [m for m in apps.get_models() if m.__module__.startswith("kitchentrace.")]
    assert len(project) == 9


def test_three_roles():
    assert len(Role) == 3


def test_three_permissions():
    assert len(Permission) == 3


def test_at_most_twenty_url_names():
    assert len({p.name for p in web_urls.urlpatterns}) <= 20


def test_at_most_sixteen_templates():
    assert len(list(TEMPLATES.rglob("*.html"))) <= 16


def test_at_most_eleven_middleware_entries():
    assert len(settings.MIDDLEWARE) <= 11


def test_templates_have_no_script_and_no_htmx_attribute():
    text = "".join(p.read_text(encoding="utf-8") for p in TEMPLATES.rglob("*.html"))
    assert "<script" not in text
    assert "hx-" not in text


def _diagrams() -> list[str]:
    return [source for page in design_documents() for _, source in mermaid_blocks(page)]


def _sequence_diagrams() -> list[str]:
    sequences = [s for s in _diagrams() if s.lstrip().startswith("sequenceDiagram")]
    assert sequences
    return sequences


def test_at_most_twelve_diagrams_outside_the_research_pages():
    assert len(_diagrams()) <= 12


def test_each_sequence_diagram_has_at_most_four_participants():
    for source in _sequence_diagrams():
        ends = {name for pair in MESSAGE.findall(source) for name in pair}
        assert len(set(DECLARED.findall(source)) | ends) <= 4


def test_each_sequence_diagram_has_at_most_twelve_messages():
    for source in _sequence_diagrams():
        assert len(MESSAGE.findall(source)) <= 12

"""The import rule of the packages: web imports kitchen and accounts, kitchen imports accounts."""

import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parent.parent.parent / "kitchentrace"
ALLOWED = {
    "accounts": {"accounts"},
    "kitchen": {"kitchen", "accounts"},
    "web": {"web", "kitchen", "accounts"},
}
NO_WEB_PARTS = ("django.http", "django.views", "django.forms", "django.shortcuts")


def _imports(path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.module


@pytest.mark.parametrize("package", sorted(ALLOWED))
def test_package_imports_follow_the_layer_rule(package):
    wrong = []
    for path in sorted((PACKAGE / package).rglob("*.py")):
        for name in _imports(path):
            parts = name.split(".")
            inner = parts[1] if parts[0] == "kitchentrace" and len(parts) > 1 else None
            if inner in ALLOWED and inner not in ALLOWED[package]:
                wrong.append(f"{path.name}: {name}")
            if package != "web" and name.startswith(NO_WEB_PARTS):
                wrong.append(f"{path.name}: {name}")
    assert wrong == []

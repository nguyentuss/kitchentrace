import importlib.util
from pathlib import Path

import pytest
from django.urls import reverse

ROOT = Path(__file__).resolve().parent.parent.parent


def _load_tool():
    spec = importlib.util.spec_from_file_location(
        "unescape_unicode", ROOT / "tools" / "unescape_unicode.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The runtime values below hold one backslash, so the source needs two.
BS = "\\"


def test_unescape_joins_surrogate_pair():
    tool = _load_tool()
    assert tool.unescape_text(BS + "ud83d" + BS + "ude00") == "\U0001f600"


def test_unescape_keeps_control_and_quote_escapes():
    tool = _load_tool()
    for code in ("000a", "0022", "005c"):
        text = BS + "u" + code
        assert tool.unescape_text(text) == text
    assert tool.unescape_text(BS + "u00e1" + BS + "u000a") == "á" + BS + "u000a"


def test_unescape_keeps_escaped_backslash():
    tool = _load_tool()
    text = BS + BS + "u00e1"
    assert tool.unescape_text(text) == text


def test_repo_has_no_unicode_escape():
    tool = _load_tool()
    assert tool.find_escapes(ROOT) == []


def test_pages_load_no_remote_script(client):
    html = client.get(reverse("login")).content.decode()
    assert '<script src="http' not in html


CHANGE_NOTES = (
    (
        "id of a pull request or an issue",
        r"\b(?:PR|MR)[- ]?#?\d+\b|(?i:\b(?:pull request|merge request|issue) #?\d+\b)",
    ),
    ("path into a plan folder", r"\bdocs/plan\b"),
    (
        "note about a later change",
        r"(?i:\b(?:planned in|removes this (?:line|mark|entry)"
        r"|in a later (?:change|pull request|release))\b)",
    ),
    ("marker of work that is not done", r"\b(?:TODO|FIXME|XXX|HACK|xfail)\b"),
    ("phrase that closes a defect id", r"(?i:\b(?:closes|fixes|resolves) (?:#|[a-z]+-?)\d+\b)"),
)


def test_text_names_no_change():
    import re

    tool = _load_tool()
    hits = []
    for path in tool._files(ROOT):
        if path == Path(__file__).resolve():
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for label, pattern in CHANGE_NOTES:
                if re.search(pattern, line):
                    hits.append(f"{path.relative_to(ROOT)}:{number}: {label}")
                    break
    assert hits == []


def _load_mermaid_tool():
    spec = importlib.util.spec_from_file_location(
        "render_mermaid", ROOT / "tools" / "render_mermaid.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_mermaid_blocks_finds_each_block(tmp_path):
    tool = _load_mermaid_tool()
    page = tmp_path / "page.md"
    page.write_text(
        "# Title\n\n```mermaid\nflowchart LR\n  A --> B\n```\n\ntext\n\n"
        "```mermaid\nsequenceDiagram\n  A->>B: hi\n```\n",
        encoding="utf-8",
    )
    blocks = tool.mermaid_blocks(page)
    assert blocks == [
        (3, "flowchart LR\n  A --> B"),
        (10, "sequenceDiagram\n  A->>B: hi"),
    ]


def test_svg_width_reads_the_view_box_of_the_root_tag():
    tool = _load_mermaid_tool()
    svg = (
        '<svg id="m" width="100%" viewBox="-8 -8 912.5 300" style="max-width: 912.5px;">'
        '<svg viewBox="0 0 10 10"></svg></svg>'
    )
    assert tool.svg_width(svg) == 912.5
    assert tool.svg_width(svg) > tool.MAX_WIDTH
    with pytest.raises(ValueError, match="viewBox"):
        tool.svg_width("<svg></svg>")


def test_mermaid_blocks_ignores_other_code(tmp_path):
    tool = _load_mermaid_tool()
    page = tmp_path / "page.md"
    page.write_text("```python\nprint(1)\n```\n", encoding="utf-8")
    assert tool.mermaid_blocks(page) == []


def test_changelog_has_the_project_version():
    import tomllib

    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## [{version}]" in changelog


def test_env_example_lists_each_variable():
    import re

    prod = (ROOT / "kitchentrace" / "settings" / "prod.py").read_text(encoding="utf-8")
    base = (ROOT / "kitchentrace" / "settings" / "base.py").read_text(encoding="utf-8")
    read = set(re.findall(r'(?:_required|_flag|environ\.get)\(\s*"([A-Z_]+)"', prod + base))
    compose = (ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8")
    read |= set(re.findall(r"\$\{([A-Z_]+)", compose))
    read.discard("DJANGO_SETTINGS_MODULE")
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    named = set(re.findall(r"^#?\s*([A-Z][A-Z_]+)=", example, flags=re.M))
    assert read - named == set()


def test_production_compose_publishes_each_port_on_loopback():
    import re

    compose = (ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8")
    lists = re.findall(r"^\s*ports:\s*\[(.*)\]\s*$", compose, re.M)
    # The test reads only a one-line list, so each ports key must be in that form.
    assert lists
    assert len(lists) == len(re.findall(r"^\s*ports:", compose, re.M))
    entries = [e.strip() for e in ",".join(lists).split(",")]
    assert [e for e in entries if not re.fullmatch(r'"127\.0\.0\.1:[^"]+"', e)] == []

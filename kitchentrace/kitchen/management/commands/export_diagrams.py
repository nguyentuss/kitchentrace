"""Writes the entity diagrams and the permission table of the documents from the code."""

from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import models

from kitchentrace.accounts import policy
from kitchentrace.accounts.models import Role
from kitchentrace.kitchen.models import (
    Batch,
    Delivery,
    Hold,
    Incident,
    Location,
    Lot,
    Serving,
    Supplier,
)

HEADER = "<!-- Written by `manage.py export_diagrams`. Do not edit by hand. -->"
ERD_FILE = "docs/generated/erd.md"
PERMISSION_FILE = "docs/generated/permission-matrix.md"

CHAIN: tuple[type[models.Model], ...] = (Supplier, Location, Delivery, Lot, Batch, Serving)
INCIDENT: tuple[type[models.Model], ...] = (Incident, Hold)

COLUMN_TYPES = {
    "BigAutoField": "bigint",
    "CharField": "string",
    "DateTimeField": "datetime",
    "DecimalField": "decimal",
    "IntegerField": "int",
    "TextField": "text",
}


def _column(field: Any) -> str:
    target = field.target_field if field.is_relation else field
    keys = [k for k, on in (("PK", field.primary_key), ("FK", field.is_relation)) if on]
    if field.unique and not field.primary_key:
        keys.append("UK")
    line = f"{COLUMN_TYPES[target.get_internal_type()]} {field.column}"
    if keys:
        line += " " + ", ".join(keys)
    if (field.null or field.blank) and not field.primary_key:
        line += ' "optional"'
    return line


def _relations(area: tuple[type[models.Model], ...]) -> list[str]:
    """The links from the area to the chain and the incident part. No link goes to `User`."""
    lines = []
    for model in area:
        for field in model._meta.get_fields():
            if field.auto_created or field.related_model not in (*CHAIN, *INCIDENT):
                continue
            shape = "}o--o{" if field.many_to_many else "|o--o{" if field.null else "||--o{"
            lines.append(f"{field.related_model.__name__} {shape} {model.__name__} : {field.name}")
    return lines


def _diagram(area: tuple[type[models.Model], ...], *, columns: bool) -> str:
    lines = _relations(area)
    for model in area if columns else ():
        lines.append(f"{model.__name__} {{")
        lines.extend(f"  {_column(f)}" for f in model._meta.concrete_fields)
        lines.append("}")
    return "\n".join(["```mermaid", "erDiagram", *(f"  {line}" for line in lines), "```"])


def erd() -> str:
    sections = [
        HEADER,
        "# Data model",
        "## Overview",
        _diagram((*CHAIN, *INCIDENT), columns=False),
        "## Chain tables",
        _diagram(CHAIN, columns=True),
        "## Incident tables",
        _diagram(INCIDENT, columns=True),
    ]
    return "\n\n".join(sections) + "\n"


def permission_table() -> str:
    header = "| Permission | " + " | ".join(f"`{r.value}`" for r in Role) + " |"
    rule = "| --- |" + " --- |" * len(Role)
    rows = [
        f"| `{p.value}` | "
        + " | ".join("yes" if policy.allows(r, p) else "no" for r in Role)
        + " |"
        for p in policy.Permission
    ]
    return "\n".join([HEADER, "", "# Permissions", "", header, rule, *rows]) + "\n"


def render_all() -> dict[str, str]:
    return {ERD_FILE: erd(), PERMISSION_FILE: permission_table()}


class Command(BaseCommand):
    help = "Write the generated diagrams and the permission table of the documents."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--check",
            action="store_true",
            help="Write nothing. Fail if a file differs from the code.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        root = Path(settings.BASE_DIR)
        stale: list[str] = []
        for name, text in render_all().items():
            path = root / name
            current = path.read_text(encoding="utf-8") if path.exists() else None
            if current == text:
                continue
            stale.append(name)
            if not options["check"]:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
        if options["check"]:
            for name in stale:
                self.stderr.write(f"Differs from the code: {name}")
            if stale:
                raise CommandError("Run `manage.py export_diagrams` to write the files again.")
        else:
            self.stdout.write(f"Wrote {len(stale)} file(s).")

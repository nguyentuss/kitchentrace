"""Render each Mermaid block of the documents, to make sure that each one parses and fits."""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUPPETEER = ROOT / "tools" / "puppeteer.json"
RESEARCH = ROOT / "docs" / "research"
MAX_WIDTH = 900
OPEN = re.compile(r"^```mermaid\s*$")
CLOSE = re.compile(r"^```\s*$")
VIEW_BOX = re.compile(r'<svg\b[^>]*?\sviewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)')


def mermaid_blocks(path: Path) -> list[tuple[int, str]]:
    """Each Mermaid block of a Markdown file as (line number, source)."""
    blocks: list[tuple[int, str]] = []
    start = 0
    lines: list[str] = []
    in_block = False
    in_other = False
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if in_block:
            if CLOSE.match(line):
                blocks.append((start, "\n".join(lines)))
                in_block = False
            else:
                lines.append(line)
        elif in_other:
            in_other = not CLOSE.match(line)
        elif OPEN.match(line):
            in_block = True
            start = number
            lines = []
        elif line.startswith("```"):
            in_other = True
    return blocks


def design_documents() -> list[Path]:
    """README.md and each page of docs/ outside docs/research/. The diagram limits apply here."""
    pages = sorted((ROOT / "docs").rglob("*.md"))
    return [ROOT / "README.md", *(p for p in pages if not p.is_relative_to(RESEARCH))]


def svg_width(svg: str) -> float:
    """The natural width in pixels of a rendered diagram, from the viewBox of its root tag."""
    match = VIEW_BOX.search(svg)
    if match is None:
        raise ValueError("The SVG has no viewBox.")
    return float(match.group(1))


def main(argv: list[str] | None = None) -> int:
    """Renders each Mermaid block and prints its width.
    Returns 1 when a block does not render or is wider than MAX_WIDTH outside docs/research/."""
    args = argv if argv is not None else sys.argv[1:]
    paths = [Path(a).resolve() for a in args] or [
        *design_documents(),
        *sorted(RESEARCH.rglob("*.md")),
    ]
    failures = 0
    total = 0
    with tempfile.TemporaryDirectory() as tmp:
        for path in paths:
            for line, source in mermaid_blocks(path):
                total += 1
                src = Path(tmp) / f"block{total}.mmd"
                out = Path(tmp) / f"block{total}.svg"
                src.write_text(source, encoding="utf-8")
                result = subprocess.run(  # noqa: S603
                    [  # noqa: S607
                        "npx",
                        "-y",
                        "@mermaid-js/mermaid-cli",
                        "-p",
                        str(PUPPETEER),
                        "-i",
                        str(src),
                        "-o",
                        str(out),
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if result.returncode != 0:
                    failures += 1
                    print(f"FAIL {path}:{line}")
                    print(result.stderr.strip())
                    continue
                width = svg_width(out.read_text(encoding="utf-8"))
                if width > MAX_WIDTH and not path.is_relative_to(RESEARCH):
                    failures += 1
                    print(f"FAIL {path}:{line} is {width:.0f} px wide, the limit is {MAX_WIDTH}")
                else:
                    print(f"ok {path}:{line} {width:.0f} px")
    print(f"{total - failures} of {total} diagrams rendered and fit")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

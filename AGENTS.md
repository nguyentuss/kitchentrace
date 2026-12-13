# Agent guide

KitchenTrace Respond is a Django application with server-rendered templates and no JavaScript.
The [design page](docs/design.md) gives the packages, the rules, and the limits.

## Commands

<!-- --8<-- [start:commands] -->
Run each command from the repo root.

| Task | Command |
| --- | --- |
| Run all tests | `uv run pytest` |
| Run one test | `uv run pytest tests/path/test_file.py::test_name` |
| Apply the coverage limits after the tests | `uv run python tools/coverage_gate.py --lines 90 --branches 80` |
| Find type errors | `uv run mypy kitchentrace` |
| Find lint errors | `uv run ruff check .` |
| Format the code | `uv run ruff format .` |
| Find literal unicode escapes | `uv run python tools/unescape_unicode.py --check .` |
| Run the Django system checks | `uv run python manage.py check` |
| Find a model change with no migration | `uv run python manage.py makemigrations --check --dry-run` |
| Write the generated pages | `uv run python manage.py export_diagrams` |
| Find a generated page that differs from the code | `uv run python manage.py export_diagrams --check` |
| Build the documents | `uv run --group docs mkdocs build --strict` |
| Serve the documents | `uv run --group docs mkdocs serve` |
| Render each diagram and measure its width | `uv run python tools/render_mermaid.py` |

`tools/render_mermaid.py` needs Node.js, and `npx` downloads a browser for it.
<!-- --8<-- [end:commands] -->

The [README](README.md#run-it) gives the commands that install and start the application.

## Rules for a change

- Make sure that each command of the CI workflows passes before a commit.
- Write a failing test first for each defect.
- Keep the layer rule of the design page. A view that writes calls one service method, and no view holds a rule.
- Write user text in Vietnamese.
- Keep each template free of script and of `hx-` attributes.
- Never catch an exception to hide a failure. Catch an error only to handle a known case.
- Keep each limit of the [limits table](docs/design.md#limits-that-a-test-holds).
- After a change of a model or of `kitchentrace/accounts/policy.py`, run `export_diagrams` and commit the pages.
- End each commit subject with `[ai]`.

## Writing rule

Each text in the repo describes the system as it is at that commit.
This rule covers each comment, docstring, name, test, and document page.

- Write in the present tense.
- State each fact one time, on the page that owns it, and link to that page from other pages.
- Do not name a pull request, an issue, a plan step, or a defect in a file.
- Do not say what the code did before, what a change removed, or what a later change does.
- Do not keep a marker of work that is not done, and do not keep a test that waits as an expected failure.
- Put the history of a change in the commit message, in the pull request description, and in `CHANGELOG.md`.

`tests/unit/test_repo_hygiene.py` finds the ids and the markers with a pattern.
A reader finds the rest.
Before a commit, search the new lines for words about history and about time, and rewrite each line that talks about a change.

Markdown in the repo uses simple English.
Write short sentences in the active voice and in simple tenses.
Do not use bold, a semicolon, a long dash, or a contraction.

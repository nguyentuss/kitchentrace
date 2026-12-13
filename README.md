# KitchenTrace Respond

KitchenTrace Respond is a web application for one institutional kitchen in Vietnam.
It records which lots went into which batches, and which batches went into which servings.
After a food safety event, it traces a lot forward to the servings, or a serving backward to its lots and suppliers.
The pages are in Vietnamese.

## Run it

<!-- --8<-- [start:run] -->
Run each command from the repo root.
The commands use `uv`, and the development configuration uses a SQLite file.

1. `uv sync`
2. `uv run python manage.py migrate`
3. `uv run python manage.py seed_demo`
4. `uv run python manage.py runserver`
5. Open `http://127.0.0.1:8000/` in a browser.

The command `seed_demo` makes the users `demo_staff`, `demo_manager`, and `demo_admin`, one for each role.
Their password is in `kitchentrace/kitchen/management/commands/seed_demo.py`.

A new database has no user.
Run `uv run python manage.py createsuperuser` to make the first user, with the role `ADMIN`.
An `ADMIN` adds the other users, the suppliers, and the locations in the admin site at `/admin/`.
<!-- --8<-- [end:run] -->

## Documents

| Page | What it owns |
| --- | --- |
| [Home](docs/index.md) | What the system does, and the list of pages |
| [Use cases](docs/use-cases.md) | The roles and the eight use cases |
| [Design](docs/design.md) | The packages, the tables, the states, the rules, the services, and the limits |
| [Flows](docs/flows.md) | A write, a trace, and an incident, step by step |
| [Security](docs/security.md) | Login, permissions, the production configuration, and the limits of the system |
| [Development](docs/development.md) | Commands, tests, CI, deployment, and the demo data |
| [Decisions](docs/decisions.md) | Each design decision and its reason |
| [AGENTS.md](AGENTS.md) | The commands and the rules for a change |
| [CHANGELOG.md](CHANGELOG.md) | The history of the releases |

To read the documents as a site, run `uv run --group docs mkdocs serve`.

# Development

## Setup

--8<-- "README.md:run"

## Commands

--8<-- "AGENTS.md:commands"

`AGENTS.md` at the repo root also gives the rules for a change.

## Tests

The tests use `pytest` and `pytest-django`, and `tests/factories.py` makes the rows.
The test configuration is `kitchentrace.settings.test`, and it turns the lockout off.
A test of the lockout turns it on again.

| Folder | What the tests hold |
| --- | --- |
| `tests/services/` | The rules, the constraints, the traces, and the users |
| `tests/views/` | The access of each URL name, the pages, the login, the headers, and the reads of each page |
| `tests/unit/` | The limits, the layer rule, the permission table, the production configuration, and the tools |

The tests run on SQLite by default.
To run them on PostgreSQL, set `DATABASE_URL` to a PostgreSQL URL.
The tests use the Django test client, and no test drives a browser.
A warning fails a test, and each warning that the tests allow has its reason in `pyproject.toml`.

## CI

The workflow `.github/workflows/ci.yml` runs on each pull request and on each push to `main`.

| Job | What it runs |
| --- | --- |
| `lint` | `ruff check`, `ruff format --check`, the escape test of `tools/unescape_unicode.py`, and `actionlint` on the workflow files |
| `test` | The Django system checks, the migration test, `pytest`, and the coverage limits, on SQLite and on PostgreSQL |
| `types` | `mypy` on `kitchentrace` |
| `deploy-check` | `manage.py check --deploy` with the production configuration |
| `audit` | `pip-audit` on the exported list of the production packages |
| `secrets` | `gitleaks` on the full history |
| `image` | A build of the image, a size limit of 300 MB, a user that is not root, and an answer from `/healthz` |

The workflow `.github/workflows/docs.yml` runs for a change of the documents, the models, the permission table, the diagram tools, or the workflow file.
A user can also start it by hand from the Actions tab.
Its job `build` runs `export_diagrams --check`, `mkdocs build --strict`, and `tools/render_mermaid.py`.
Its job `publish` puts the site on GitHub Pages after a push to `main` or a start by hand on `main`.

## Deployment

The image runs `gunicorn` as a user that is not root, with the production configuration.
Its health check reads `/healthz`, which answers `ok` while the database answers.

```mermaid
flowchart LR
  browser([Browser]) --> proxy[TLS proxy]
  proxy --> web["web container: gunicorn and Django"]
  web --> db[(PostgreSQL container)]
```

| File | What it starts |
| --- | --- |
| `docker-compose.yml` | The service `web` with the development configuration, a SQLite file in a volume, and the Django development server |
| `docker-compose.prod.yml` | The service `db` with PostgreSQL, the one-time service `migrate`, and the service `web` with the production configuration |

The production compose file reads `.env`.
Copy `.env.example` to `.env`, and set each value as its note says.
The production compose file publishes port 8000 on the loopback address `127.0.0.1` of the host.
The TLS proxy runs on that host, outside the compose files, and sends the requests to that port.

## Demo data

The command `seed_demo` loads this data set, and a second run adds no row.
With the production configuration, the command stops with an error and writes nothing.
`tests/services/test_tracing.py` uses its numbers.

| Record | Content |
| --- | --- |
| Users | `demo_staff`, `demo_manager`, and `demo_admin`, one for each role |
| Supplier A | `NCC Hòa Phát` |
| Supplier B | `Rau Xanh Đà Lạt` |
| Locations | `Line 1 (ngày)` and `Line 2 (đêm)` |
| Delivery D1 | From supplier A, with the lots L1 and L2 |
| Delivery D2 | From supplier B, with the lot L3 |
| Lot L1 | `Thịt heo`, with the supplier code `LOT-HP-0610-A` |
| Lot L2 | `Gạo`, with no supplier code |
| Lot L3 | `Rau cải` |
| Batch B1 | `thịt kho`, from L1 |
| Batch B2 | `cơm`, from L2 |
| Batch B3 | `canh cải`, from L1 and L3 |
| Serving S1 | `Line 1 (ngày)`, headcount 300, with B1 and B2 |
| Serving S2 | `Line 2 (đêm)`, headcount 120, with B1, B2, and B3 |
| Serving S3 | `Line 1 (ngày)`, headcount 80, with B2 |
| Incident I1 | Open, with the origin S1 |

| Trace | Result |
| --- | --- |
| Forward from L1 | Batches B1 and B3, servings S1 and S2, headcount 420 |
| Forward from L2 | Batch B2, servings S1, S2, and S3, headcount 500 |
| Forward from L3 | Batch B3, serving S2, headcount 120 |
| Backward from S1 | Batches B1 and B2, lots L1 and L2, supplier A |
| Backward from S2 | Batches B1, B2, and B3, lots L1, L2, and L3, suppliers A and B |
| Backward from S3 | Batch B2, lot L2, supplier A |

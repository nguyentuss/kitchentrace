# Changelog

All notable changes to this project are in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- A user can start the docs workflow by hand from the Actions tab, and a change of the workflow file starts it.

## [0.3.0] - 2026-12-13

Version 0.3.0 is a small tracing core for one kitchen.
Version 0.2.0 is the last version with the larger system.

### Changed

- The system has nine tables: `User`, `Supplier`, `Location`, `Delivery`, `Lot`, `Batch`, `Serving`, `Incident`, and `Hold`.
- Each user has one of three roles, `STAFF`, `MANAGER`, or `ADMIN`, and three permissions decide each access.
- A delivery, a batch, and a serving each need one or more links to the step before, so a trace has no gap.
- A serving links to its batches directly.
- A trace returns a forward result or a backward result, and each trace reads the database two times at most.
- An incident has one flow: report, hold a lot, end the hold, and close.
- The system reads the state of a lot and of an incident from the rows, and no table stores a state.
- A delivery, a batch, and a serving keep the user who recorded it and the time of the event that the user enters.
- An incident and a hold keep the user who acted and a time that the system sets.
- An `ADMIN` manages users, suppliers, and locations in the Django admin site, and the admin site shows no event table.
- The pages are in Vietnamese and use no JavaScript.
- The documents are seven pages and two generated pages, with 12 diagrams.
- A test and `tools/render_mermaid.py` hold the [limits of the design](docs/design.md#limits-that-a-test-holds).

### Removed

- Organizations and memberships. One installation serves one kitchen.
- The fourth role and the fine-grained permissions.
- Provenance states, gap nodes, exception queues, resolve pages, duplicate and conflict handling, supplier aliases, and proxy lots.
- Products, meals, meal batches, session meals, roster counts, and the headcount mismatch.
- The lineage graph, the trace explorer, and its script.
- Incident states, incident guards, hold scopes, hold states, assignees, deadlines, and the escalation of overdue holds.
- The audit hash chain and the command `verify_audit_chain`.
- Evidence files, the private file store, the upload rules, the dossier, and the CSV export.
- Notifications and retained samples.
- One-time codes, the forced password change, the idle limit of a session, the user pages, and the command `create_org_admin`.
- htmx, the JavaScript files, the English text, and the language switch.
- The browser tests and the accessibility scan in CI.

### Security

- Behind the TLS proxy, the lockout counts the client address that the proxy adds to `X-Forwarded-For`. Failed logins of one person do not lock the user name for other people.
- The production compose file publishes port 8000 on the loopback address of the host. The TLS proxy runs on that host and sends the requests to that port.
- The command `seed_demo` stops with the production configuration and writes nothing.

## [0.2.0] - 2026-12-11

### Added

- A `kitchentrace` package with one configuration module each for development, test, and production.
- A policy table that gives each role its permissions, with class-based views, forms, and services.
- A screen to create meals and to link batches to meals.
- A lineage graph that serves each trace, with gap nodes for each missing link.
- Incident and hold workflows with guards, held lots, and scheduled escalation of overdue holds.
- An audit hash chain, a private store for evidence files, and the command `verify_audit_chain`.
- Provenance changes and resolve actions for each exception queue.
- Password rules, lockout, session limits, one-time codes, and user management, with the command `create_org_admin`.
- English text, shared page parts, and capture forms that work on phones.
- An incident workspace with scope holds, a notification preview, and a keyboard trace explorer.
- The endpoint `/healthz`, a production image, and a production compose file.
- Browser tests, type analysis, a coverage gate, a deploy audit, a dependency audit, and a secret scan in CI.
- Product, architecture, security, developer, and operations pages, and a release workflow for the image.

### Changed

- The model uses constraints, relations, and enums in place of free text.
- A trace of user data reads the lineage graph in at most six queries.
- The duplicate delivery test compares local dates.
- A form reads number and date fields and shows an error for bad text.
- The sample form lists only the meals and batches of the organization.
- The project uses `uv` and Django 6.1.

### Fixed

- The incident workspace and the incident trace page no longer fail with `TemplateSyntaxError`.
- Logout sends a POST request.
- The run steps in the README work because the lock file holds Pillow.
- The report CSV and the trace no longer show data of another organization.
- A GET request from the read-only role no longer changes a hold.
- A confirmed hold blocks its lot.
- The README and the docs pages show real characters in place of escapes.
- Each provenance state has a production caller.

### Removed

- The model `IncidentTask` and the hold states that no code set.
- The module `incidents/permissions.py` and the old `trace` package.
- The literal unicode escapes in 20 files.

### Security

- Evidence files are private and are served only through views that confirm the organization.
- Uploads must pass an extension, a first-bytes, and a size test.
- Production stops without `SECRET_KEY`, `ALLOWED_HOSTS`, and `DATABASE_URL`, and it sets secure cookies, HSTS, and the proxy header.
- `SECRET_KEY_FALLBACKS` lets an operator rotate the secret key without ending sessions.
- The image runs as a user without root rights.

# Design

## Packages and the layer rule

The code has three packages in `kitchentrace/`, and an import goes in one direction.

```mermaid
flowchart TB
  browser([Browser])
  subgraph app["kitchentrace"]
    web["web: views, forms, URL names"]
    kitchen["kitchen: tables, rules, services, trace"]
    accounts["accounts: User, Role, permission table"]
  end
  db[(Database)]
  browser --> web
  web --> kitchen
  web --> accounts
  kitchen --> accounts
  kitchen --> db
  accounts --> db
```

The layer rules are these.

- `web` imports `kitchen` and `accounts`, and `kitchen` imports `accounts`.
- No other import between the three packages is legal.
- `kitchen` and `accounts` import nothing from `django.http`, `django.views`, `django.forms`, or `django.shortcuts`.
- A view holds no rule.
- A view that writes reads the form, calls one service method, and shows the result or the error.
- A trace page calls one trace method, and the incident page calls two.
- Each service method that writes runs in one transaction and puts the acting user on the row.
- `tests/unit/test_layers.py` reads the imports of each module and fails on a wrong direction.

The templates are in the folder `templates/` at the repo root.
The views in `kitchentrace/web/views.py` share four base classes.

| Class | What it does |
| --- | --- |
| `Guarded` | Sends a visitor to the login page, and gives a user with the wrong role the answer 403 |
| `Rows` | Shows the newest 100 rows of one table |
| `Record` | Reads a form, calls one service method, and shows a rule error on the form |
| `IncidentAction` | Takes a POST on an incident, calls one service method, and goes back to the incident page |

## Data model

The project has nine tables.
Six tables hold the chain: `Supplier`, `Delivery`, `Lot`, `Batch`, `Serving`, and `Location`.
Two tables hold the incident part: `Incident` and `Hold`.
The ninth table is `User`, the Django user with one more column, `role`.

The [data model page](generated/erd.md) shows the eight tables of the chain and of the incident part, with each column.
The command `export_diagrams` writes that page from the models.
Each link in its drawings carries the name of the field that holds it.
The drawings show what the database allows, and the rules below add the links that each event needs.

The drawings leave out the seven links to `User`.

| Table | Columns that point to `User` |
| --- | --- |
| `Delivery` | `recorded_by` |
| `Batch` | `recorded_by` |
| `Serving` | `recorded_by` |
| `Incident` | `reported_by`, `closed_by` |
| `Hold` | `placed_by`, `ended_by` |

`Batch.lots` and `Serving.batches` are plain Django `ManyToManyField` links with no extra column.
Django and `django-axes` add their own tables, such as the sessions, the admin log, and the login attempts.

The database holds these constraints.

- Each foreign key uses `PROTECT`, so a row that another row needs stays.
- `one_active_hold_per_lot` is a unique index on `lot` for the holds with an empty `ended_at`.
- `hold_end_is_complete` says that `outcome`, `ended_by`, and `ended_at` are all empty or all set.
- `incident_close_is_complete` says that `closed_by` and `closed_at` are both empty or both set.
- `lot_quantity_positive` says that `quantity` is above 0.
- `serving_headcount_positive` says that `headcount` is 1 or more.

Two enums are columns.
`Role` has the values `STAFF`, `MANAGER`, and `ADMIN`.
`HoldOutcome` has the values `RELEASED` and `DISCARDED`.
The enum `LotState` is not a column.
It names the state that `Lot.objects.with_state()` reads from the holds.

## States

No table has a state column.
The system reads each state from the rows, so two columns can never disagree.

```mermaid
stateDiagram-v2
  [*] --> Available: delivery recorded
  Available --> Held: hold placed
  Held --> Available: hold ends as RELEASED
  Held --> Discarded: hold ends as DISCARDED
  Discarded --> [*]
```

```mermaid
stateDiagram-v2
  [*] --> Open: incident reported
  Open --> Closed: closed with no active hold
  Closed --> [*]
```

| State | How the system reads it | Code |
| --- | --- | --- |
| Lot `Held` | The lot has a hold with an empty `ended_at` | `Lot.objects.with_state()` |
| Lot `Discarded` | The lot has a hold with the outcome `DISCARDED` | `Lot.objects.with_state()` |
| Lot `Available` | The lot has no hold of these two kinds | `Lot.objects.available()` |
| Incident `Open` | `closed_at` is empty | `IncidentService` |
| Batch that the kitchen can serve | Each lot of the batch is `Available` | `Batch.objects.servable()` |

## Rules

The domain has six rules.
Each error is a subclass of `RuleError` in `kitchentrace/kitchen/errors.py`, and its message is user text.

| Rule | Statement | Error |
| --- | --- | --- |
| R1 | A batch uses only lots in the state `Available` | `LotNotUsable` |
| R2 | A serving uses only batches that the kitchen can serve | `BatchNotServable` |
| R3 | A hold needs an open incident and a lot in the state `Available` | `IncidentNotOpen`, `LotNotUsable` |
| R4 | An incident closes only after each of its holds ended | `IncidentNotOpen`, `HoldStillActive` |
| R5 | A delivery, a batch, and a serving each have one or more links to the step before | `EmptyLink` |
| R6 | A hold ends one time | `HoldNotActive` |

The form offers only the legal choices.
The service applies the rule again and raises the error, and the view shows it on the form.
A service locks the lot rows in the order of their ids before it applies R1, R2, or R3.
Thus a hold and a use of one lot run one after the other.
A service also locks the incident row or the hold row before it applies R3, R4, or R6.

The end of a hold and the close of an incident fill the empty columns of their row one time.
The [security page](security.md#limits-of-the-system) gives the rows that no page and no admin action changes.

## Services

The services are in `kitchentrace/kitchen/services.py` and `kitchentrace/kitchen/tracing.py`.
The view makes each `CaptureService` and each `IncidentService` with the acting user.
The [use cases page](use-cases.md#the-eight-use-cases) gives the URL name and the service method of each use case.

| Method | Result | Errors |
| --- | --- | --- |
| `CaptureService.record_delivery(supplier, received_at, lots, invoice_ref="")` | `Delivery`, with one lot for each `LotInput` | `EmptyLink` |
| `CaptureService.record_batch(dish, prepared_at, lots)` | `Batch` | `EmptyLink`, `LotNotUsable` |
| `CaptureService.record_serving(location, served_at, headcount, batches)` | `Serving` | `EmptyLink`, `BatchNotServable` |
| `IncidentService.report(title, description, serving=None)` | `Incident` | None |
| `IncidentService.hold(incident, lot)` | `Hold` | `IncidentNotOpen`, `LotNotUsable` |
| `IncidentService.end_hold(hold, outcome)` | `Hold` | `HoldNotActive` |
| `IncidentService.close(incident, conclusion)` | `Incident` | `IncidentNotOpen`, `HoldStillActive` |
| `TraceService.forward(lot)` | `ForwardTrace` | None |
| `TraceService.backward(serving)` | `BackwardTrace` | None |
| `TraceService.exposure(incident)` | The servings that got food from a lot that the incident holds or held | None |

A `LotInput` has the fields `product`, `quantity`, `unit`, and `supplier_lot_code`.
The two trace results are frozen dataclasses.

| Result | Fields |
| --- | --- |
| `ForwardTrace` | The lot, each batch with its servings, each serving one time, and the sum of the headcounts |
| `BackwardTrace` | The serving, each batch with its lots, each lot one time, and each supplier one time |

Each trace method reads the database two times at most, for each size of the data.
`tests/services/test_tracing.py` holds this limit.
`tests/views/test_queries.py` holds a limit for each page, and the count stays the same for more rows.
The limit is 10 reads for `incident_detail` and 6 reads for each other page that it tests.

## URL names

The system has 20 URL names.

| URL name | Path | View | Permission |
| --- | --- | --- | --- |
| `login` | `/login/` | `Login` | None |
| `logout` | `/logout/` | Django `LogoutView` | None |
| `password_change` | `/password/` | `PasswordChange` | Login |
| `password_change_done` | `/password/done/` | Django `PasswordChangeDoneView` | Login |
| `home` | `/` | Django `TemplateView` with `home.html` | Login |
| `delivery_list` | `/deliveries/` | `DeliveryList` | `RECORD` |
| `delivery_new` | `/deliveries/new/` | `DeliveryNew` | `RECORD` |
| `batch_list` | `/batches/` | `BatchList` | `RECORD` |
| `batch_new` | `/batches/new/` | `BatchNew` | `RECORD` |
| `serving_list` | `/servings/` | `ServingList` | `RECORD` |
| `serving_new` | `/servings/new/` | `ServingNew` | `RECORD` |
| `lot_list` | `/lots/` | `LotList` | `RECORD` |
| `incident_new` | `/incidents/new/` | `IncidentNew` | `RECORD` |
| `trace_lot` | `/trace/lot/<int:pk>/` | `TraceLot` | `INVESTIGATE` |
| `trace_serving` | `/trace/serving/<int:pk>/` | `TraceServing` | `INVESTIGATE` |
| `incident_list` | `/incidents/` | `IncidentList` | `INVESTIGATE` |
| `incident_detail` | `/incidents/<int:pk>/` | `IncidentDetail` | `INVESTIGATE` |
| `incident_close` | `/incidents/<int:pk>/close/` | `IncidentClose` | `INVESTIGATE` |
| `hold_new` | `/incidents/<int:pk>/holds/` | `HoldNew` | `INVESTIGATE` |
| `hold_end` | `/holds/<int:pk>/end/` | `HoldEnd` | `INVESTIGATE` |

`Login` and `PasswordChange` are the Django views with the template `form.html`.
`/healthz` is an answer of `HealthCheckMiddleware`, and `/admin/` is the Django admin site.
`tests/views/routes.py` holds one row for each URL name, and the access tests read it.

## Limits that a test holds

`tests/unit/test_design_budget.py` holds each limit in this table except the last one.
`tools/render_mermaid.py` holds the width limit, because a width needs a render.
A change that needs more room raises the number in the test, so growth is a visible choice.

| Measure | Limit |
| --- | --- |
| Tables of the project | 9 |
| Roles | 3 |
| Permissions | 3 |
| URL names | 20 |
| Templates | 16 |
| `<script` tags and `hx-` attributes in the templates | 0 |
| Middleware entries | 11 |
| Mermaid diagrams outside `docs/research/` | 12 |
| Participants in one sequence diagram | 4 |
| Messages in one sequence diagram | 12 |
| Natural width of one diagram in pixels | 900 |

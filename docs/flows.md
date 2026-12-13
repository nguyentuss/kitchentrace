# Flows

Each drawing shows the main steps of one kind of request.
The [design page](design.md#services) gives each service method and its errors.

## A write

Each write follows this flow.
The drawing shows a batch.
A delivery, a serving, and an incident report follow the same pattern with their own form, service method, and next page.

```mermaid
sequenceDiagram
    actor staff as Staff
    participant view as BatchNew view
    participant service as CaptureService
    participant db as Database
    staff->>view: POST the batch form
    view->>view: read the form
    view->>service: record_batch(...)
    service->>db: count Available lots
    service->>db: insert the batch
    service-->>view: Batch
    view-->>staff: redirect to batch_list
```

The service takes the dish, the time, and the lots, and it inserts the batch with its lot links.
The steps from `record_batch` to the insert run in one transaction.
If a lot is not `Available`, the service raises `LotNotUsable` and writes nothing.
The view then shows the form again with the message of the error.

## A trace

A trace reads and never writes.
The drawing shows a forward trace.
A backward trace takes the same steps with `TraceServing` and `TraceService.backward`.

```mermaid
sequenceDiagram
    actor manager as Manager
    participant view as TraceLot view
    participant service as TraceService
    participant db as Database
    manager->>view: GET trace_lot
    view->>db: read the lot
    view->>service: forward(lot)
    service->>db: read the batches
    service->>db: read the servings
    service-->>view: ForwardTrace
    view-->>manager: show the trace page
```

## An incident

An incident uses both services.
The report of an incident is a write like the first flow, so the drawing starts at the manager.

```mermaid
sequenceDiagram
    actor manager as Manager
    participant view as Incident views
    participant incidents as IncidentService
    participant trace as TraceService
    manager->>view: GET incident_detail
    view->>trace: backward(serving)
    view->>trace: exposure(incident)
    view-->>manager: show the incident
    manager->>view: POST hold_new
    view->>incidents: hold(incident, lot)
    view-->>manager: redirect to the page
    manager->>view: POST hold_end
    view->>incidents: end_hold(hold, ...)
    manager->>view: POST incident_close
    view->>incidents: close(incident, ...)
    view-->>manager: redirect to the page
```

The incident page shows the sources of the origin serving and the exposed servings.
The view calls `backward` only for an incident that names its origin serving.
`hold_new` takes a lot, `hold_end` takes an outcome, and `incident_close` takes a conclusion.
Each POST goes back to `incident_detail`, so the page reads the exposed servings again after each action.
If a service raises a rule error, the view shows the incident page again with the message of the error.

# Use cases

## Roles

The system has three roles in a strict order.
Each role can do all that the role above it in the table can do, and one more thing.
The [security page](security.md#roles-and-permissions) gives the permission of each role.

| Role | Person | What the role adds |
| --- | --- | --- |
| `STAFF` | Cook or storekeeper | Records deliveries, batches, servings, and incident reports |
| `MANAGER` | Kitchen manager | Traces lots and servings, holds lots, and closes incidents |
| `ADMIN` | Owner of the installation | Manages users, suppliers, and locations in the Django admin site |

## Diagram

Mermaid has no use case diagram type, so the drawing is a flowchart.
A manager also has each use case of the staff role.
An admin also has each use case of the manager role.

```mermaid
flowchart LR
  staff((Staff))
  manager((Manager))
  admin((Admin))
  subgraph system["KitchenTrace"]
    uc1([UC1 Record a delivery])
    uc2([UC2 Record a batch])
    uc3([UC3 Record a serving])
    uc4([UC4 Report an incident])
    uc5([UC5 Trace forward or backward])
    uc6([UC6 Hold a lot or end a hold])
    uc7([UC7 Close an incident])
    uc8([UC8 Manage users and master data])
  end
  staff --> uc1
  staff --> uc2
  staff --> uc3
  staff --> uc4
  manager --> uc5
  manager --> uc6
  manager --> uc7
  admin --> uc8
```

## The eight use cases

| Id | Use case | Lowest role | URL name | Service method |
| --- | --- | --- | --- | --- |
| UC1 | Record a delivery | `STAFF` | `delivery_new` | `CaptureService.record_delivery` |
| UC2 | Record a batch | `STAFF` | `batch_new` | `CaptureService.record_batch` |
| UC3 | Record a serving | `STAFF` | `serving_new` | `CaptureService.record_serving` |
| UC4 | Report an incident | `STAFF` | `incident_new` | `IncidentService.report` |
| UC5 | Trace forward or backward | `MANAGER` | `trace_lot`, `trace_serving` | `TraceService.forward`, `TraceService.backward` |
| UC6 | Hold a lot or end a hold | `MANAGER` | `hold_new`, `hold_end` | `IncidentService.hold`, `IncidentService.end_hold` |
| UC7 | Close an incident | `MANAGER` | `incident_close` | `IncidentService.close` |
| UC8 | Manage users and master data | `ADMIN` | `/admin/` | Django admin site |

A delivery form has one row for each lot.
The button "Thêm một lô" shows one more row and saves nothing.

An incident report can name the serving where the problem started.
The incident page shows the backward trace of that serving.
The page also shows the exposed servings, as `TraceService.exposure` on the [design page](design.md#services) defines them.

The lot list links each lot to its forward trace.
The serving list links each serving to its backward trace.
These links show for a `MANAGER` and an `ADMIN` only.

The [flows page](flows.md) shows the steps of a write, a trace, and an incident.
The [design page](design.md#rules) gives the rules that each use case obeys.

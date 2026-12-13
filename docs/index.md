# KitchenTrace Respond

KitchenTrace Respond is a web application for one institutional kitchen in Vietnam.
After a food safety event, it answers two questions.
Which lots went into food that the kitchen served?
How many people ate that food?

## The chain

The kitchen records three events.
A delivery brings lots from a supplier.
A batch is one cooked dish, and it uses lots.
A serving gives batches to the people at one location.

```mermaid
flowchart TD
  supplier([Supplier]) --> delivery[Delivery]
  delivery --> lot[Lot]
  lot --> batch[Batch]
  batch --> serving[Serving]
  serving --> location([Location])
```

Each event has one or more links to the step before it.
Thus the chain has no gap.

## The two directions of a trace

| Direction | Start | Question |
| --- | --- | --- |
| Forward | One lot | Which servings got food from this lot, and how many people ate it |
| Backward | One serving | Which lots, deliveries, and suppliers fed this serving |

## Pages

| Page | What it owns |
| --- | --- |
| [Use cases](use-cases.md) | The roles and the eight use cases |
| [Design](design.md) | The packages, the tables, the states, the rules, the services, the URL names, and the limits |
| [Data model](generated/erd.md) | The tables and their columns, written from the code |
| [Flows](flows.md) | A write, a trace, and an incident, step by step |
| [Security](security.md) | Login, passwords, permissions, headers, the production configuration, and the limits of the system |
| [Permissions](generated/permission-matrix.md) | The permissions of each role, written from the code |
| [Development](development.md) | Setup, commands, tests, CI, deployment, and the demo data |
| [Decisions](decisions.md) | Each design decision and its reason |

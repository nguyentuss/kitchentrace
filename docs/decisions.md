# Decisions

Each section states one rule of the system and its reason.
The other pages describe how the code holds each rule.

## One installation serves one kitchen

The system has no organization table and no tenant key.
A kitchen that needs the system runs its own installation.
The reason is cost.
A tenant key runs through each table, each query, and each test, and one kitchen does not need it.

## Three roles in a strict order

The roles are `STAFF`, `MANAGER`, and `ADMIN`, and each role adds one permission to the role before it.
The three permissions match the three duties in a kitchen: record, investigate, and administer.
A strict order lets one small table decide each access, and a reader can check the whole table at a glance.

## Each event needs its link

A delivery has one or more lots, a batch uses one or more lots, and a serving uses one or more batches.
The system refuses an event without its link.
Thus a trace never meets a gap, and the system needs no state for an unknown link.
The cost is that a record that nobody entered does not exist for a trace.

## A serving links to its batches

A serving names the batches that it served, with no meal or menu table between them.
The two questions of a trace need only the path from a batch to a serving.

## A trace is two typed results

`TraceService` returns a `ForwardTrace` or a `BackwardTrace`, and not a general graph.
Each result answers one of the two questions, and the template reads its fields.
Each trace reads the database two times at most, so a trace stays fast for a large kitchen.

## One incident flow

An incident follows one path: report, hold a lot, end the hold, and close.
A hold covers one lot and ends one time, as `RELEASED` or `DISCARDED`.
One path gives one form for each step, and each rule has one error.

## The system reads each state from the rows

No table stores a state.
The state of a lot comes from its holds, and the state of an incident comes from `closed_at`.
With one stored fact, two stored states can never disagree.
For example, the end of a hold can never put a discarded lot back into use.

## Each row keeps its user and its time

A delivery, a batch, and a serving each name the user who recorded it and the time of the event that the user enters.
An incident and a hold name the user who acted and a time that the system sets.
The user and the time answer the usual question of an inspector: who recorded what, and when.
The cost is that no hash chain protects the rows against a person with access to the database.

## The system keeps no file

The system stores no photo, no lab document, and no report file.
A file store needs private storage, upload rules, and a backup, and the trace does not need a file.

## The system sends no message and keeps no sample

The system sends no email or chat message, and it has no table for a retained food sample.
The manager reads the incident page and calls people directly.
The rule `QĐ 1246/QĐ-BYT` asks a kitchen to keep food samples, and the kitchen keeps that record outside the system.

## Login with a lockout is the whole account feature

A user logs in with a password, and `django-axes` locks a user name and a client address after 5 failures.
The system has no second factor and no idle limit.
The [security page](security.md#limits-of-the-system) lists what this leaves open.

## The pages use no JavaScript and one language

The templates hold no script, and the pages are in Vietnamese.
A page with no script needs no front-end build, and the content security policy needs no exception for a script.
The users of one kitchen in Vietnam read Vietnamese.

## Users, suppliers, and locations live in the Django admin site

An `ADMIN` manages these rows in the Django admin site.
The admin site gives these pages with no view code, and Django writes each change to its admin log.
The admin site shows no event table, so no admin action changes or deletes a link of a trace.

## A test holds the size and the layer rule

A test holds each limit of the [limits table](design.md#limits-that-a-test-holds), and `tests/unit/test_layers.py` holds the direction of the imports.
With a test that holds its size, a small system stays small.

## Each text describes the system as it is

Each comment, name, test, and page states what the system does at that commit.
A note about a change is true for a short time, and then it stays in the file as a false line.
The commit message, the pull request description, and `CHANGELOG.md` hold the history, where it stays true.

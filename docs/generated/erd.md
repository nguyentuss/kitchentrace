<!-- Written by `manage.py export_diagrams`. Do not edit by hand. -->

# Data model

## Overview

```mermaid
erDiagram
  Supplier ||--o{ Delivery : supplier
  Delivery ||--o{ Lot : delivery
  Lot }o--o{ Batch : lots
  Location ||--o{ Serving : location
  Batch }o--o{ Serving : batches
  Serving |o--o{ Incident : serving
  Incident ||--o{ Hold : incident
  Lot ||--o{ Hold : lot
```

## Chain tables

```mermaid
erDiagram
  Supplier ||--o{ Delivery : supplier
  Delivery ||--o{ Lot : delivery
  Lot }o--o{ Batch : lots
  Location ||--o{ Serving : location
  Batch }o--o{ Serving : batches
  Supplier {
    bigint id PK
    string name UK
  }
  Location {
    bigint id PK
    string name UK
  }
  Delivery {
    bigint id PK
    bigint supplier_id FK
    datetime received_at
    string invoice_ref "optional"
    bigint recorded_by_id FK
  }
  Lot {
    bigint id PK
    bigint delivery_id FK
    string product
    string supplier_lot_code "optional"
    decimal quantity
    string unit
  }
  Batch {
    bigint id PK
    string dish
    datetime prepared_at
    bigint recorded_by_id FK
  }
  Serving {
    bigint id PK
    bigint location_id FK
    datetime served_at
    int headcount
    bigint recorded_by_id FK
  }
```

## Incident tables

```mermaid
erDiagram
  Serving |o--o{ Incident : serving
  Incident ||--o{ Hold : incident
  Lot ||--o{ Hold : lot
  Incident {
    bigint id PK
    string title
    text description
    bigint serving_id FK "optional"
    bigint reported_by_id FK
    datetime reported_at
    bigint closed_by_id FK "optional"
    datetime closed_at "optional"
    text conclusion "optional"
  }
  Hold {
    bigint id PK
    bigint incident_id FK
    bigint lot_id FK
    bigint placed_by_id FK
    datetime placed_at
    string outcome "optional"
    bigint ended_by_id FK "optional"
    datetime ended_at "optional"
  }
```

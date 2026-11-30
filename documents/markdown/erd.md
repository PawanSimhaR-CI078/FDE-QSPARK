# QSPARK — Entity Relationship Diagram (ERD)

**Source of truth:** `oracle/02_schema.sql` / the live Oracle database. This file is generated from the executable schema — the tables, columns, foreign keys, indexes and triggers below were read from the `NOV_2026_BATCH` schema and match `markdown/db.md`.

There are **11 tables**. There is no `payments` table (the wallet *is* the payment
record), no `error_logs` table (errors are logged to the application log), and no
`vehicles`, `qr_codes`, `admins`, `customers` or `super_admins` tables.

> **Historical reference.** The 26 Nov 2026 runtime write-backend selector and audit-read endpoint are documented in `markdown/technical-spec.md` and `markdown/api.md`; the table set is unchanged.

Every table ends with the six mandatory columns, in this exact order:
`created_by`, `created_at`, `updated_by`, `updated_at`, `reserved1`, `reserved2`.
There are only **two** reserved columns.

---

## Tables at a glance

```
users ──┬──< bookings ──┬──< booking_events
        │       │        └──< wallet_transactions ──┐
        │       ├──< revenue_collections >──────────┘
        │       └──< cancellation_rules (applied_cancellation_rule_id)
        ├──< wallet_transactions
        ├──< audit_logs          (created_by / updated_by)
        └──< system_settings     (created_by / updated_by)

floors ──< parking_slots >── vehicle_types
                    │
                    └──< bookings

revenue_collections ──> wallet_transactions   (customer leg, UNIQUE)
revenue_collections ──> wallet_transactions   (Super Admin leg, UNIQUE)
```

---

## Table definitions

### `audit_logs`

| Column | Type | PK | Not null | Default | FK |
|---|---|:--:|:--:|---|---|
| `audit_log_id` | INTEGER | yes | yes | `—` | — |
| `action_type` | TEXT |  | no | `—` | — |
| `entity_type` | TEXT |  | no | `—` | — |
| `entity_id` | INTEGER |  | yes | `—` | — |
| `old_values` | TEXT |  | yes | `—` | — |
| `new_values` | TEXT |  | yes | `—` | — |
| `created_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `created_at` | TEXT |  | no | `datetime('now')` | — |
| `updated_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `updated_at` | TEXT |  | no | `datetime('now')` | — |
| `reserved1` | TEXT |  | yes | `—` | — |
| `reserved2` | TEXT |  | yes | `—` | — |

Indexes: `idx_qspark_al_entity`

### `booking_events`

| Column | Type | PK | Not null | Default | FK |
|---|---|:--:|:--:|---|---|
| `event_id` | INTEGER | yes | yes | `—` | — |
| `booking_id` | INTEGER |  | no | `—` | bookings.booking_id (RESTRICT) |
| `event_type` | TEXT |  | no | `—` | — |
| `scan_method` | TEXT |  | no | `—` | — |
| `event_note` | TEXT |  | yes | `—` | — |
| `created_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `created_at` | TEXT |  | no | `datetime('now')` | — |
| `updated_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `updated_at` | TEXT |  | no | `datetime('now')` | — |
| `reserved1` | TEXT |  | yes | `—` | — |
| `reserved2` | TEXT |  | yes | `—` | — |

Indexes: `idx_qspark_be_booking`, `qspark_uq_one_entry`, `qspark_uq_one_exit`

### `bookings`

| Column | Type | PK | Not null | Default | FK |
|---|---|:--:|:--:|---|---|
| `booking_id` | INTEGER | yes | yes | `—` | — |
| `booking_reference` | TEXT |  | no | `—` | — |
| `user_id` | INTEGER |  | no | `—` | users.user_id (RESTRICT) |
| `slot_id` | INTEGER |  | no | `—` | parking_slots.slot_id (RESTRICT) |
| `vehicle_format` | TEXT |  | no | `—` | — |
| `vehicle_number` | TEXT |  | no | `—` | — |
| `booked_from` | DATETIME |  | no | `—` | — |
| `booked_until` | DATETIME |  | no | `—` | — |
| `hold_expires_at` | TEXT |  | yes | `—` | — |
| `hourly_rate_applied` | NUMERIC |  | no | `—` | — |
| `overstay_rate_applied` | NUMERIC |  | no | `—` | — |
| `estimated_amount` | NUMERIC |  | no | `—` | — |
| `booking_status` | TEXT |  | no | `'HELD'` | — |
| `applied_cancellation_rule_id` | INTEGER |  | yes | `—` | cancellation_rules.rule_id (SET NULL) |
| `created_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `created_at` | TEXT |  | no | `datetime('now')` | — |
| `updated_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `updated_at` | TEXT |  | no | `datetime('now')` | — |
| `reserved1` | TEXT |  | yes | `—` | — |
| `reserved2` | TEXT |  | yes | `—` | — |

Indexes: `idx_qspark_bookings_user_status`, `idx_qspark_bookings_slot`, `idx_qspark_bookings_status`, `qspark_uq_active_vehicle`; `booking_reference` is indexed by UNIQUE constraint `UQ_QSPARK_BOOKINGS_REFERENCE`

### `cancellation_rules`

| Column | Type | PK | Not null | Default | FK |
|---|---|:--:|:--:|---|---|
| `rule_id` | INTEGER | yes | yes | `—` | — |
| `rule_code` | TEXT |  | no | `—` | — |
| `rule_name` | TEXT |  | no | `—` | — |
| `min_hours_before` | NUMERIC |  | yes | `—` | — |
| `max_hours_before` | NUMERIC |  | yes | `—` | — |
| `is_no_show` | INTEGER |  | no | `0` | — |
| `refund_percent` | NUMERIC |  | no | `—` | — |
| `penalty_percent` | NUMERIC |  | no | `0` | — |
| `description` | TEXT |  | yes | `—` | — |
| `is_active` | INTEGER |  | no | `1` | — |
| `created_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `created_at` | TEXT |  | no | `datetime('now')` | — |
| `updated_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `updated_at` | TEXT |  | no | `datetime('now')` | — |
| `reserved1` | TEXT |  | yes | `—` | — |
| `reserved2` | TEXT |  | yes | `—` | — |

Indexes: `idx_qspark_cr_active`

### `floors`

| Column | Type | PK | Not null | Default | FK |
|---|---|:--:|:--:|---|---|
| `floor_id` | INTEGER | yes | yes | `—` | — |
| `floor_code` | TEXT |  | no | `—` | — |
| `floor_status` | TEXT |  | no | `'OPEN'` | — |
| `created_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `created_at` | TEXT |  | no | `datetime('now')` | — |
| `updated_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `updated_at` | TEXT |  | no | `datetime('now')` | — |
| `reserved1` | TEXT |  | yes | `—` | — |
| `reserved2` | TEXT |  | yes | `—` | — |

Indexes: `idx_qspark_floors_status`

### `parking_slots`

| Column | Type | PK | Not null | Default | FK |
|---|---|:--:|:--:|---|---|
| `slot_id` | INTEGER | yes | yes | `—` | — |
| `floor_id` | INTEGER |  | no | `—` | floors.floor_id (RESTRICT) |
| `vehicle_type_id` | INTEGER |  | no | `—` | vehicle_types.vehicle_type_id (NO ACTION) |
| `slot_number` | TEXT |  | no | `—` | — |
| `control_status` | TEXT |  | no | `'ACTIVE'` | — |
| `created_by` | INTEGER |  | yes | `—` | — |
| `created_at` | TEXT |  | no | `datetime('now')` | — |
| `updated_by` | INTEGER |  | yes | `—` | — |
| `updated_at` | TEXT |  | no | `datetime('now')` | — |
| `reserved1` | TEXT |  | yes | `—` | — |
| `reserved2` | TEXT |  | yes | `—` | — |

Indexes: `idx_qspark_ps_floor`, `idx_qspark_ps_vtype`, `idx_qspark_ps_status`

### `revenue_collections`

| Column | Type | PK | Not null | Default | FK |
|---|---|:--:|:--:|---|---|
| `collection_id` | INTEGER | yes | yes | `—` | — |
| `source_user_id` | INTEGER |  | no | `—` | users.user_id (RESTRICT) |
| `super_admin_user_id` | INTEGER |  | no | `—` | users.user_id (RESTRICT) |
| `booking_id` | INTEGER |  | no | `—` | bookings.booking_id (RESTRICT) |
| `customer_wallet_transaction_id` | INTEGER |  | no | `—` | wallet_transactions.transaction_id (RESTRICT) |
| `super_admin_wallet_transaction_id` | INTEGER |  | no | `—` | wallet_transactions.transaction_id (RESTRICT) |
| `collection_type` | TEXT |  | no | `—` | — |
| `amount` | NUMERIC |  | no | `—` | — |
| `created_by` | INTEGER |  | yes | `—` | — |
| `created_at` | TEXT |  | no | `datetime('now')` | — |
| `updated_by` | INTEGER |  | yes | `—` | — |
| `updated_at` | TEXT |  | no | `datetime('now')` | — |
| `reserved1` | TEXT |  | yes | `—` | — |
| `reserved2` | TEXT |  | yes | `—` | — |

Indexes: `idx_qspark_rc_booking`

### `system_settings`

| Column | Type | PK | Not null | Default | FK |
|---|---|:--:|:--:|---|---|
| `setting_id` | INTEGER | yes | yes | `—` | — |
| `setting_key` | TEXT |  | no | `—` | — |
| `setting_value` | TEXT |  | no | `—` | — |
| `description` | TEXT |  | yes | `—` | — |
| `created_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `created_at` | TEXT |  | no | `datetime('now')` | — |
| `updated_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `updated_at` | TEXT |  | no | `datetime('now')` | — |
| `reserved1` | TEXT |  | yes | `—` | — |
| `reserved2` | TEXT |  | yes | `—` | — |

Indexes: `idx_qspark_ss_key` removed; `setting_key` is indexed by UNIQUE constraint `UQ_QSPARK_SYSTEM_SETTINGS_KEY`

### `users`

| Column | Type | PK | Not null | Default | FK |
|---|---|:--:|:--:|---|---|
| `user_id` | INTEGER | yes | yes | `—` | — |
| `admin_id` | TEXT |  | yes | `—` | — |
| `full_name` | TEXT |  | no | `—` | — |
| `email` | TEXT |  | yes | `—` | — |
| `phone` | TEXT |  | no | `—` | — |
| `gender` | TEXT |  | yes | `—` | — |
| `company_name` | TEXT |  | yes | `—` | — |
| `username` | TEXT |  | yes | `—` | — |
| `password_hash` | TEXT |  | yes | `—` | — |
| `role` | TEXT |  | no | `—` | — |
| `wallet_balance` | NUMERIC |  | no | `1000` | — |
| `account_status` | TEXT |  | no | `'PENDING'` | — |
| `created_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `created_at` | TEXT |  | no | `datetime('now')` | — |
| `updated_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `updated_at` | TEXT |  | no | `datetime('now')` | — |
| `reserved1` | TEXT |  | yes | `—` | — |
| `reserved2` | TEXT |  | yes | `—` | — |

Indexes: `idx_qspark_users_role`, `idx_qspark_users_status`

### `vehicle_types`

| Column | Type | PK | Not null | Default | FK |
|---|---|:--:|:--:|---|---|
| `vehicle_type_id` | INTEGER | yes | yes | `—` | — |
| `type_name` | TEXT |  | no | `—` | — |
| `hourly_rate` | NUMERIC |  | no | `—` | — |
| `overstay_rate` | NUMERIC |  | no | `—` | — |
| `is_active` | INTEGER |  | no | `1` | — |
| `created_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `created_at` | TEXT |  | no | `datetime('now')` | — |
| `updated_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `updated_at` | TEXT |  | no | `datetime('now')` | — |
| `reserved1` | TEXT |  | yes | `—` | — |
| `reserved2` | TEXT |  | yes | `—` | — |

Indexes: `idx_qspark_vtypes_active`

### `wallet_transactions`

| Column | Type | PK | Not null | Default | FK |
|---|---|:--:|:--:|---|---|
| `transaction_id` | INTEGER | yes | yes | `—` | — |
| `transaction_reference` | TEXT |  | no | `—` | — |
| `user_id` | INTEGER |  | no | `—` | users.user_id (RESTRICT) |
| `booking_id` | INTEGER |  | yes | `—` | bookings.booking_id (SET NULL) |
| `transaction_type` | TEXT |  | no | `—` | — |
| `direction` | TEXT |  | no | `—` | — |
| `amount` | NUMERIC |  | no | `—` | — |
| `balance_after` | NUMERIC |  | no | `—` | — |
| `description` | TEXT |  | yes | `—` | — |
| `created_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `created_at` | TEXT |  | no | `datetime('now')` | — |
| `updated_by` | INTEGER |  | yes | `—` | users.user_id (SET NULL) |
| `updated_at` | TEXT |  | no | `datetime('now')` | — |
| `reserved1` | TEXT |  | yes | `—` | — |
| `reserved2` | TEXT |  | yes | `—` | — |

Indexes: `idx_qspark_wt_user`, `idx_qspark_wt_booking`


---

## Foreign keys

| Child table | Column | Parent | On delete |
|---|---|---|---|
| `bookings` | `user_id` | `users.user_id` | RESTRICT |
| `bookings` | `slot_id` | `parking_slots.slot_id` | RESTRICT |
| `bookings` | `applied_cancellation_rule_id` | `cancellation_rules.rule_id` | SET NULL |
| `booking_events` | `booking_id` | `bookings.booking_id` | RESTRICT |
| `booking_events` | `created_by` / `updated_by` | `users.user_id` | SET NULL |
| `wallet_transactions` | `user_id` | `users.user_id` | RESTRICT |
| `wallet_transactions` | `booking_id` | `bookings.booking_id` | SET NULL |
| `wallet_transactions` | `created_by` / `updated_by` | `users.user_id` | SET NULL |
| `revenue_collections` | `source_user_id` | `users.user_id` | RESTRICT |
| `revenue_collections` | `super_admin_user_id` | `users.user_id` | RESTRICT |
| `revenue_collections` | `booking_id` | `bookings.booking_id` | RESTRICT |
| `revenue_collections` | `customer_wallet_transaction_id` | `wallet_transactions.transaction_id` | RESTRICT (UNIQUE) |
| `revenue_collections` | `super_admin_wallet_transaction_id` | `wallet_transactions.transaction_id` | RESTRICT (UNIQUE) |
| `parking_slots` | `floor_id` | `floors.floor_id` | RESTRICT |
| `parking_slots` | `vehicle_type_id` | `vehicle_types.vehicle_type_id` | RESTRICT |
| `audit_logs` | `created_by` / `updated_by` | `users.user_id` | SET NULL |
| `system_settings` | `created_by` / `updated_by` | `users.user_id` | SET NULL |

No cascade deletes anywhere: history is never destroyed by removing a parent row.

---

## Indexes

| Index | Table | Columns | Purpose |
|---|---|---|---|
| `idx_qspark_users_role` | `users` | `role` | Role-based queries |
| `idx_qspark_users_status` | `users` | `account_status` | Status filtering |
| `idx_qspark_floors_status` | `floors` | `floor_status` | Floor status filtering |
| `idx_qspark_vtypes_active` | `vehicle_types` | `is_active` | Active vehicle types |
| `idx_qspark_ps_floor` | `parking_slots` | `floor_id` | Slots by floor |
| `idx_qspark_ps_vtype` | `parking_slots` | `vehicle_type_id` | Slots by vehicle type |
| `idx_qspark_ps_status` | `parking_slots` | `control_status` | Status-based slot queries |
| `idx_qspark_bookings_user_status` | `bookings` | `user_id, booking_status` | User bookings by status |
| `idx_qspark_bookings_slot` | `bookings` | `slot_id` | Bookings for a slot |
| `idx_qspark_bookings_status` | `bookings` | `booking_status` | Status filtering |
| `qspark_uq_active_vehicle` | `bookings` | `vehicle_number` (partial) | UNIQUE where status in HELD/CONFIRMED |
| `idx_qspark_cr_active` | `cancellation_rules` | `is_active` | Active rules |
| `idx_qspark_wt_user` | `wallet_transactions` | `user_id` | Wallet history |
| `idx_qspark_wt_booking` | `wallet_transactions` | `booking_id` | Booking ledger |
| `idx_qspark_be_booking` | `booking_events` | `booking_id` | Events for a booking |
| `qspark_uq_one_entry` | `booking_events` | `booking_id` (partial) | UNIQUE where event_type = ENTRY |
| `qspark_uq_one_exit` | `booking_events` | `booking_id` (partial) | UNIQUE where event_type = EXIT |
| `idx_qspark_al_entity` | `audit_logs` | `entity_type, entity_id` | Audit lookup |
| `idx_qspark_rc_booking` | `revenue_collections` | `booking_id` | Revenue per booking |

`booking_reference` and `system_settings.setting_key` are indexed by their UNIQUE constraints (`UQ_QSPARK_BOOKINGS_REFERENCE`, `UQ_QSPARK_SYSTEM_SETTINGS_KEY`); the two redundant explicit indexes were removed from `oracle/02_schema.sql` on 2026-11-30. `wallet_transactions.transaction_reference` is UNIQUE (declared inline, so it has no separate index name) and `revenue_collections.customer_wallet_transaction_id` and `super_admin_wallet_transaction_id` are each UNIQUE.

---

## Triggers

15 enabled triggers: 11 `TRG_QSPARK_*_BI` identity triggers from `oracle/04_identity.sql` (one per table, populate the PK from its `QSPARK_*_SEQ` sequence on INSERT when the PK is NULL) and 4 business-rule triggers from `oracle/02_schema.sql`.

| Trigger | Table | Timing | Purpose |
|---|---|---|---|
| `trg_qspark_users_bi` | `users` | BEFORE INSERT | Identity: `QSPARK_USERS_SEQ` |
| `trg_qspark_floors_bi` | `floors` | BEFORE INSERT | Identity: `QSPARK_FLOORS_SEQ` |
| `trg_qspark_vtypes_bi` | `vehicle_types` | BEFORE INSERT | Identity: `QSPARK_VEHICLE_TYPES_SEQ` |
| `trg_qspark_cr_bi` | `cancellation_rules` | BEFORE INSERT | Identity: `QSPARK_CANCELLATION_RULES_SEQ` |
| `trg_qspark_ps_bi` | `parking_slots` | BEFORE INSERT | Identity: `QSPARK_PARKING_SLOTS_SEQ` |
| `trg_qspark_bookings_bi` | `bookings` | BEFORE INSERT | Identity: `QSPARK_BOOKINGS_SEQ` |
| `trg_qspark_wt_bi` | `wallet_transactions` | BEFORE INSERT | Identity: `QSPARK_WALLET_TRANSACTIONS_SEQ` |
| `trg_qspark_be_bi` | `booking_events` | BEFORE INSERT | Identity: `QSPARK_BOOKING_EVENTS_SEQ` |
| `trg_qspark_al_bi` | `audit_logs` | BEFORE INSERT | Identity: `QSPARK_AUDIT_LOGS_SEQ` |
| `trg_qspark_rc_bi` | `revenue_collections` | BEFORE INSERT | Identity: `QSPARK_REVENUE_COLLECTIONS_SEQ` |
| `trg_qspark_ss_bi` | `system_settings` | BEFORE INSERT | Identity: `QSPARK_SYSTEM_SETTINGS_SEQ` |
| `trg_qspark_no_overlapping_bookings` | `bookings` | BEFORE INSERT | Aborts when the same slot already has an overlapping HELD/CONFIRMED booking |
| `trg_qspark_booking_status_transitions` | `bookings` | BEFORE UPDATE OF booking_status | Aborts illegal status transitions |
| `trg_qspark_exit_requires_entry` | `booking_events` | BEFORE INSERT | Aborts an EXIT event when no ENTRY exists |
| `trg_qspark_protect_active_user_delete` | `users` | BEFORE DELETE | Blocks physical deletion of a user with active bookings (forces soft delete) |

---

## Mermaid diagram

```mermaid
erDiagram
    USERS ||--o{ BOOKINGS : "books"
    USERS ||--o{ WALLET_TRANSACTIONS : "owns"
    USERS ||--o{ AUDIT_LOGS : "creates/updates"
    USERS ||--o{ SYSTEM_SETTINGS : "creates/updates"
    USERS ||--o{ REVENUE_COLLECTIONS : "source user"
    USERS ||--o{ REVENUE_COLLECTIONS : "receiving Super Admin"

    FLOORS ||--o{ PARKING_SLOTS : "contains"
    VEHICLE_TYPES ||--o{ PARKING_SLOTS : "categorises"

    PARKING_SLOTS ||--o{ BOOKINGS : "allocated as"
    BOOKINGS ||--o{ BOOKING_EVENTS : "produces"
    BOOKINGS ||--o{ WALLET_TRANSACTIONS : "posts"
    BOOKINGS ||--o{ REVENUE_COLLECTIONS : "generates"
    BOOKINGS }o--o| CANCELLATION_RULES : "applies"

    WALLET_TRANSACTIONS ||--o| REVENUE_COLLECTIONS : "customer leg"
    WALLET_TRANSACTIONS ||--o| REVENUE_COLLECTIONS : "Super Admin leg"
```

Column-level detail is in `markdown/db.md`; the Mermaid block above is a summary and
the per-table tables in this file are the accurate reference.

> See `database-and-api-reference.md` for full column-level schema and Oracle migration notes.

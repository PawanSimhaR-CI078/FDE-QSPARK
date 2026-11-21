# QSPARK OIC integration map — CTO split + booking microservice (authoritative)

Status: project + all 3 connections created; 0 active integrations (first `QSPARK_AUTH_V1` attempt failed with `ICS-18122` and was discarded)
Updated: 2026-11-20
Research: `VERSION 3.0/OIC details/` (index: `00-README.md`)

## Confirmed decisions

- **GET operations: ORDS only**, with **one** exception — `QSPARK_SLOTS_READ_V1`, a child integration of the booking microservice that calls ORDS through a REST Invoke connection. All 34 handlers in `oracle/08b_ords_reads.sql` stay live.
- **POST / PUT / PATCH / DELETE: OIC only**, including login and QR scan.
- **One OIC project** holds every connection and integration, including the database connection.
- **CEO microservice directive (20 Nov 2026):** one functional flow — booking — is built as a true microservice: a parent orchestration with connected child integrations, each with its own error scope. Every other domain stays an individual pass-through integration.
- **Runtime switch is mandatory (user requirement, 20 Nov 2026):** `WRITE_BACKEND=ORDS|OIC`, default `ORDS`. Flip writes without code edits or redeploy; both paths keep the same JSON/status contract.

Cancelled: the 7-integration / GET-dispatcher / 63-wrapper design and the Phase A/B OIC-fronts-ORDS design.

## Booking microservice — the one orchestrated flow

```text
INT01 QSPARK_BOOKING_FLOW_V1  (parent, 1 REST trigger)
   ├─ scope get  → INT02 QSPARK_SLOTS_READ_V1     → QSPARK ORDS (REST Invoke) → GET api/slots/availability
   └─ scope book → INT03 QSPARK_BOOKING_WRITES_V1 → QSPARK Database → sp_booking_hold + sp_booking_confirm
```

Each child has its own fault handler. An error in either child (`get` or `book`) bubbles to the parent's global scope, which stops the flow and returns `{code, step, error}` (`step` = `get` | `book`). Downstream audit/table handling is not ours. No notify scope, no email logic.

## Backend switch design

- GET always uses ORDS directly, except the one slot-availability child above.
- Flask routes call 4 write functions in `src/services/ords.py`: `ords_post`, `ords_put`, `ords_patch`, `ords_delete`. One env flag `WRITE_BACKEND=ORDS|OIC` (default `ORDS`) routes those 4 to `src/services/oic.py` when `OIC`.
- `.env.example` documents the flag; `.env` is never overwritten. About 40 call sites keep their current function names.
- **Never delete `oracle/08c_ords_writes.sql` handlers.** The ORDS write path stays runnable so rollback is one env change.
- Cutover = flip `WRITE_BACKEND`; rollback = flip it back. Parity tests compare both paths first.

## Live OIC inventory (reported by user, 2026-11-20)

| Object | Actual name | Type / role | Status |
|---|---|---|---|
| Project | `QSPARK Management System` | OIC project | **Created** |
| DB connection | `Qspark Database` | Oracle ATP — **Trigger and Invoke** (wallet + password) | **Created inside project, connection tested** |
| REST trigger connection | `QSPARK WRITE TRIGGER` | REST Trigger | **Created inside project** |
| REST invoke connection | `QSPARK ORDS` | REST Invoke | **Created inside project, test passed** |
| Integrations | — | — | **0 active** |

The DB connection's "Trigger" role is unused; drag it into the Invoke lane only. Standalone `QSPARK GET TRIGGER` stays untouched.

## Connections — final count: 3

| Name | Role used | Adapter | Purpose |
|---|---|---|---|
| `Qspark Database` | Invoke | Oracle ATP (wallet + password) | All 31 write stored-procedure calls |
| `QSPARK WRITE TRIGGER` | Trigger | REST | Trigger on all 8 integrations |
| `QSPARK ORDS` | Invoke | REST | Slot-availability child calls ORDS GET |

No fourth connection is in scope. No email/SMTP or notification connection exists. `QSPARK ORDS` Base URI: `https://ga97be9115f23e9-moviestreamworkshop.adb.ap-mumbai-1.oraclecloudapps.com/ords/nov_2026_batch/qsparking/api/v3/` (REST Invoke, Basic Authentication, username `NOV_2026_BATCH`; `moviestreamworkshop_high` is the wallet service name). The resource path is configured per operation, not on the connection.

## Integrations — final count: 8

| # | Integration | Ops | Shape |
|---:|---|---:|---|
| 1 | `QSPARK_AUTH_V1` | 2 | pass-through |
| 2 | `QSPARK_ADMIN_USERS_V1` | 4 | pass-through |
| 3 | `QSPARK_SUPER_ADMIN_ADMINS_V1` | 4 | pass-through |
| 4 | `QSPARK_BOOKING_WRITES_V1` | 5 | pass-through + book child |
| 5 | `QSPARK_ADMIN_CONFIG_V1` | 6 | pass-through |
| 6 | `QSPARK_SUPER_ADMIN_INFRA_V1` | 10 | pass-through |
| 7 | `QSPARK_SLOTS_READ_V1` | 1 | microservice child (get slots) |
| 8 | `QSPARK_BOOKING_FLOW_V1` | 1 | microservice parent (orchestration) |

Operation → wrapper detail: `VERSION 3.0/OIC details/06-integration-map-revised.md`.

## Multiverb capacity

Max 11 operations per multiverb REST trigger. Pass-through load: `2 / 4 / 4 / 5 / 6 / 10` = 31 operations; `QSPARK_SUPER_ADMIN_INFRA_V1` has 1 spare slot. The parent has 1 trigger and the slots child has 1, so the 11-cap is not a constraint for them. Business identifiers required: `actor_id`, `booking_ref`, `operation`.

## Write wrappers — generated and compiled VALID

`oracle/10_oic_write_wrappers.sql` is generated by `tools/gen_oic_wrappers.py` from `oracle/08c_ords_writes.sql` (30 write handlers) plus the login handler in `oracle/08d_ords_auth.sql`. Package `QSPARK_OIC_WRITE` has 31 procedures; PACKAGE and PACKAGE BODY both compiled `VALID` in `NOV_2026_BATCH` on 2026-11-20. Signature: `p_dummy IN`, `p_actor_id IN`, `p_path IN CLOB`, `p_payload IN CLOB`, `p_token IN VARCHAR2`, `p_json OUT CLOB`. Regenerate from the generator; never hand-edit the SQL. Run scripts in SQL Developer only — never silently.

## Totals

| Item | Count |
|---|---:|
| OIC projects | 1 (created) |
| OIC connections in project | 3 of 3 created |
| OIC integrations | 0 of 8 active |
| Multiverb write operations | 31 |
| Microservice child GET operations in OIC | 1 |
| Orchestration triggers | 1 |
| Total OIC operations | 33 |
| ORDS GET handlers kept | 34 |

## Status log

| Date | Event |
|---|---|
| 2026-11-19 | `QSPARK GET TRIGGER` REST connection created (standalone, empty). |
| 2026-11-19 | CTO revised plan: GET→ORDS, writes→OIC, one project. |
| 2026-11-20 | Oracle docs researched; 6 write integrations mapped; GET dispatcher cancelled. |
| 2026-11-20 | Project `QSPARK Management System` created. |
| 2026-11-20 | `Qspark Database` ATP connection created inside project, Trigger+Invoke, test passed. |
| 2026-11-20 | `oracle/10_oic_write_wrappers.sql` compiled VALID (31 procedures). |
| 2026-11-20 | First `QSPARK_AUTH_V1` trigger attempt failed with `ICS-18122: Another artifact already exists with the name entered`; no node was created. Integration discarded; build fresh. |
| 2026-11-20 | CEO microservice directive: one booking orchestration with child integrations and per-scope error handling. Plan re-cut to 3 connections / 8 integrations / 33 operations. |
| 2026-11-20 | Booking flow trimmed to two scopes (`get`, `book`); no notify/email scope; child errors return to parent, downstream audit out of scope. |
| 2026-11-20 | All 3 connections created: `QSPARK WRITE TRIGGER` (REST Trigger), `QSPARK ORDS` (REST Invoke, Basic auth, username `NOV_2026_BATCH`, base `.../api/v3/`, test passed). |

## Open items

- Decide atomic booking step: combined PL/SQL procedure (recommended) or saga compensation for hold+confirm.
- Build the 6 pass-through integrations, then `QSPARK_SLOTS_READ_V1`, then `QSPARK_BOOKING_FLOW_V1`.
- Confirm the 8 project endpoint URLs after activation.
- Confirm Flask↔OIC auth (internal token + actor id).
- Decide whether to retire standalone `QSPARK GET TRIGGER`.

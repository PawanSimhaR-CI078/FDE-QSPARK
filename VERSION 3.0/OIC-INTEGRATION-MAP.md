# QSPARK OIC Integration Map — living document

Status: proposed baseline; implementation not started
Owner: Pawan Simha R
Created: 2026-11-19
Last updated: 2026-11-19
Location: `VERSION 3.0/OIC-INTEGRATION-MAP.md`

## 0. How to use this file

- Update the **Status** column on every OIC change.
- Never store passwords, wallet secrets or tokens here. Store only names, types, usage and timestamps.
- Keep `resource` enum values stable: Flask will call them by name.
- One wrapper routine per `resource`/write case. No SQL inside OIC switches.

---

## 1. Current OIC inventory — reported by user, 19 Nov 2026

### 1.1 Connections

| Name | Type | Adapter / auth | Current usage | Status | Last updated |
|---|---|---|---|---|---|
| `QSPARK DATABASE` | Invoke | Oracle Autonomous ATP — wallet + password | Not used in any integration yet. Intended invoke target for every DB activity. | Configured | Nov 19, 2026 01:20:32 PM IST |
| `QSPARK GET TRIGGER` | Trigger | REST | Not used in any integration yet. Intended trigger for the single GET dispatcher. | Configured | Nov 19, 2026 05:46:32 PM IST |

### 1.2 Integrations

| Name | Trigger | Status |
|---|---|---|
| — | — | **0 integrations created** |

---

## 2. Decisions locked for Phase B

1. OIC is the only application-facing caller of QSPARK data objects; Flask never calls Oracle/ORDS directly for data.
2. The existing ORDS module stays installed and untouched, but no new ORDS REST connection is planned because the DB connection already exists.
3. All GET requests go into **one** integration: `QSPARK_GET_DISPATCHER_V1`.
4. Writes are split into **six** resource-family integrations, not one mega-write integration.
5. Role is never caller-supplied. OIC passes `actor_user_id`; the wrapper derives role from `QSPARK_USERS`.
6. Response shape stays identical to ORDS: success is the resource JSON; error is `{"code":<n>,"error":"..."}`; HTTP is always 200 and Flask maps `code`.
7. Wrapper layer: `QSPARK_OIC_READ` (functions returning `CLOB`) and `QSPARK_OIC_WRITE` (procedures with `p_json OUT CLOB`).

---

## 3. Connection plan

| # | Connection name | Type | Needed for | Status |
|---:|---|---|---|---|
| 1 | `QSPARK DATABASE` | Invoke | All DB reads and writes | **Already created** |
| 2 | `QSPARK GET TRIGGER` | Trigger | `QSPARK_GET_DISPATCHER_V1` only | **Already created, empty** |
| 3 | `QSPARK WRITE TRIGGER` | Trigger | The six write integrations | **Planned — create before write phase** |

**Count:** 2 exist today; **3 total** for full V3. For the GET-only phase, no new connection is needed. If you prefer to avoid a third connection, rename `QSPARK GET TRIGGER` to `QSPARK REST TRIGGER` and reuse it for writes — but the separated name is cleaner for audit.

---

## 4. Master integration map

| # | Integration name | Trigger conn. | Invoke conn. | Cases | Phase | Status | Depends on |
|---:|---|---|---|---:|---|---|---|
| 1 | `QSPARK_GET_DISPATCHER_V1` | `QSPARK GET TRIGGER` | `QSPARK DATABASE` | 34 GET resources | B1 | **To build first** | `QSPARK_OIC_READ` package |
| 2 | `QSPARK_AUTH_V1` | `QSPARK WRITE TRIGGER` | `QSPARK DATABASE` | 2 (`login`, `profile_update`) | B2 | Planned | `QSPARK_OIC_WRITE` package |
| 3 | `QSPARK_BOOKING_WRITES_V1` | `QSPARK WRITE TRIGGER` | `QSPARK DATABASE` | 5 (hold, confirm, cancel, QR generate, QR scan) | B2 | Planned | #2 pattern |
| 4 | `QSPARK_ADMIN_USERS_V1` | `QSPARK WRITE TRIGGER` | `QSPARK DATABASE` | 4 (create, update, delete, wallet adjust) | B2 | Planned | #2 pattern |
| 5 | `QSPARK_ADMIN_CONFIG_V1` | `QSPARK WRITE TRIGGER` | `QSPARK DATABASE` | 4 (slot control, rule create/update/delete) | B2 | Planned | #2 pattern |
| 6 | `QSPARK_SUPER_ADMIN_ADMINS_V1` | `QSPARK WRITE TRIGGER` | `QSPARK DATABASE` | 4 (create, update, delete, status) | B2 | Planned | #2 pattern |
| 7 | `QSPARK_SUPER_ADMIN_INFRA_V1` | `QSPARK WRITE TRIGGER` | `QSPARK DATABASE` | 10 (wallet, floors, slots, booking cancel, system status, page access) | B2 | Planned | #2 pattern |

**Total integrations: 7** — 1 GET dispatcher + 6 write integrations.
**Total DB wrapper routines: 63** — 34 read functions + 29 write procedures, matching the 63 proxied Flask routes.

---

## 5. Integration 1 detail — `QSPARK_GET_DISPATCHER_V1`

### 5.1 Trigger

```http
GET /qspark/read?resource=<enum>&id=<n>&ref=<text>&floor_id=<n>&vehicle_type_id=<n>&date_from=<date>&date_to=<date>&status=<text>&floor=<text>&vehicle_type=<text>&user_search=<text>
X-QSPARK-Internal-Token: <shared server-to-server token>
X-QSPARK-Actor-Id: <user_id>
```

### 5.2 Switch rules

- Switch key: `resource` query parameter.
- Fixed whitelist only; unknown value → `{"code":400,"error":"Unknown resource"}`.
- Aliases get their own enum value but call the same wrapper.
- The switch never builds SQL. It only invokes the mapped wrapper.
- `actor_role` is never accepted; wrapper derives it from `actor_user_id`.
- CSV resources return `text/csv`; all others return `application/json`; HTTP stays 200.

### 5.3 GET case map (34 cases)

| # | `resource` | Wrapper `QSPARK_OIC_READ.fn_…` | Params | Allowed roles |
|---:|---|---|---|---|
| 1 | `health` | `health` | — | public |
| 2 | `auth_me` | `auth_me` | actor | authenticated |
| 3 | `slots_floors` | `slots_floors` | — | public |
| 4 | `slots_vtypes` | `slots_vtypes` | — | public |
| 5 | `slots_availability` | `slots_availability` | `floor_id`, `vehicle_type_id` | public |
| 6 | `slot_item` | `slot_item` | `id` | public |
| 7 | `booking_item` | `booking_item` | `ref`, actor | owner or Admin+ |
| 8 | `bookings_my` | `bookings_my` | actor | authenticated |
| 9 | `wallet_tx_me` | `wallet_tx_me` | actor | authenticated |
| 10 | `system_status` | `system_status` | — | public |
| 11 | `page_access` | `page_access` | actor | any authenticated |
| 12 | `admin_floors` | `admin_floors` | — | Admin+ |
| 13 | `admin_vtypes` | `admin_vtypes` | — | Admin+ |
| 14 | `admin_slots` | `admin_slots` | `floor_id` | Admin+ |
| 15 | `admin_dashboard` | `admin_dashboard` | — | Admin+ |
| 16 | `admin_bookings` | `admin_bookings` | `date_from`, `date_to`, `status`, `floor`, `vehicle_type`, `user_search` | Admin+ |
| 17 | `admin_users` | `admin_users` | — | Admin+ |
| 18 | `admin_user` | `admin_user` | `id` | Admin+ |
| 19 | `admin_user_wallet` | `admin_user_wallet` | `id` | Admin+ |
| 20 | `admin_rules` | `admin_rules` | — | Admin+ |
| 21 | `report_occupancy` | `report_occupancy` | `date_from`, `date_to` | Admin+ |
| 22 | `report_revenue` | `report_revenue` | `date_from`, `date_to` | Admin+ |
| 23 | `report_revenue_summary` | `report_revenue_summary` | `date_from`, `date_to` | SUPER_ADMIN |
| 24 | `report_occupancy_csv` | `report_occupancy_csv` | `date_from`, `date_to` | SUPER_ADMIN |
| 25 | `report_revenue_csv` | `report_revenue_csv` | `date_from`, `date_to` | SUPER_ADMIN |
| 26 | `analytics_overview` | `analytics_overview` | — | SUPER_ADMIN |
| 27 | `analytics_overtime` | `analytics_overtime` | — | SUPER_ADMIN |
| 28 | `analytics_floor_heatmap` | `analytics_floor_heatmap` | — | SUPER_ADMIN |
| 29 | `analytics_revenue` | `analytics_revenue` | `date_from`, `date_to` | SUPER_ADMIN |
| 30 | `super_admins` | `super_admins` | — | SUPER_ADMIN |
| 31 | `super_admin` | `super_admin` | `id` | SUPER_ADMIN |
| 32 | `super_user_wallet` | `super_user_wallet` | `id` | SUPER_ADMIN |
| 33 | `super_report_occupancy_csv` | `report_occupancy_csv` | `date_from`, `date_to` | SUPER_ADMIN — alias of #24 |
| 34 | `super_report_revenue_csv` | `report_revenue_csv` | `date_from`, `date_to` | SUPER_ADMIN — alias of #25 |

---

## 6. Wrapper package plan

### 6.1 `QSPARK_OIC_READ` — 34 functions returning `CLOB`

Same names as section 5.3 with prefix `fn_`. Each function:

1. Derives role from `p_actor_user_id` via `QSPARK_USERS`.
2. Checks allowed roles / ownership.
3. Returns the exact existing JSON shape.
4. Returns `{"code":<n>,"error":"..."}` on failure; never raises to OIC.

If the OIC DB adapter cannot consume a `CLOB` function return, convert each to a procedure with `p_json OUT CLOB`.

### 6.2 `QSPARK_OIC_WRITE` — 29 procedures with `p_json OUT CLOB`

| Integration | Procedures |
|---|---|
| `QSPARK_AUTH_V1` | `sp_login`, `sp_profile_update` |
| `QSPARK_BOOKING_WRITES_V1` | `sp_booking_hold`, `sp_booking_confirm`, `sp_booking_cancel`, `sp_booking_qr_generate`, `sp_booking_qr_scan` |
| `QSPARK_ADMIN_USERS_V1` | `sp_admin_user_create`, `sp_admin_user_update`, `sp_admin_user_delete`, `sp_admin_user_wallet_adjust` |
| `QSPARK_ADMIN_CONFIG_V1` | `sp_admin_slot_control`, `sp_rule_create`, `sp_rule_update`, `sp_rule_delete` |
| `QSPARK_SUPER_ADMIN_ADMINS_V1` | `sp_super_admin_create`, `sp_super_admin_update`, `sp_super_admin_delete`, `sp_super_admin_status` |
| `QSPARK_SUPER_ADMIN_INFRA_V1` | `sp_super_user_wallet_adjust`, `sp_floor_create`, `sp_floor_update`, `sp_floor_delete`, `sp_slot_create`, `sp_slot_update`, `sp_slot_delete`, `sp_super_booking_cancel`, `sp_system_status_update`, `sp_page_access_patch` |

Write rules: role/ownership checked inside the procedure; money changes and audit rows in one transaction; ledger references unique; aliases share cases.

---

## 7. Build order

| Step | Owner | Action | Exit criteria |
|---:|---|---|---|
| 1 | You | Move this file to `VERSION 3.0/OIC-INTEGRATION-MAP.md` after switching agents | File exists in repo |
| 2 | Me | Generate `oracle/09_oic_read_wrappers.sql` (34 functions) | Compiles VALID in Oracle |
| 3 | You | Create first integration `QSPARK_GET_DISPATCHER_V1`; attach `QSPARK GET TRIGGER` + `QSPARK DATABASE` | Integration saved |
| 4 | You | Add 34 switch cases using section 5.3 | All cases mapped |
| 5 | Me | Add Flask `DATA_BACKEND=OIC_DB` adapter for GET only | Parity on 34 GETs |
| 6 | You | Create `QSPARK WRITE TRIGGER`, then the 6 write integrations | 7 integrations total |
| 7 | Me | Generate `oracle/10_oic_write_wrappers.sql` (29 procedures) | Compiles VALID; financial tests pass |
| 8 | Both | Flip default to OIC for all routes; keep ORDS installed | Full parity; docs updated |

---

## 8. Status log

| Date | Event | Updated by |
|---|---|---|
| 2026-11-19 | `QSPARK DATABASE` connection configured with wallet + password | User |
| 2026-11-19 | `QSPARK GET TRIGGER` REST connection configured, empty, intended for all GETs | User |
| 2026-11-19 | 0 integrations created; 7-integration / 3-connection map proposed | AI |
| 2026-11-19 | Map saved in repo at `VERSION 3.0/OIC-INTEGRATION-MAP.md` | AI |

---

## 9. Open items

- Confirm the 7-integration split (1 GET + 6 write) with the CEO.
- Confirm whether to add `QSPARK WRITE TRIGGER` or reuse/relabel the existing REST trigger.
- Provide the OIC base URL and the Flask↔OIC auth model.
- Confirm `CLOB` function return support in the OIC DB adapter; otherwise use `OUT CLOB` procedures.
- ~~Copy this draft into `VERSION 3.0/OIC-INTEGRATION-MAP.md` after leaving Plan mode.~~ Done 2026-11-19.

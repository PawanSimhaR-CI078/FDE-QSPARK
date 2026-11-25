# Revised OIC object map — CTO split + CEO booking microservice

Status: authoritative object/contract map. Updated 2026-11-20.
Live state: 1 project, 3 connections, 0 active integrations. First `QSPARK_AUTH_V1` attempt failed with `ICS-18122` and was discarded.

## Connections — final count: 3 (all created)

| Name | Role | Adapter | Usage | Status |
|---|---|---|---|---|
| `Qspark Database` | Trigger + Invoke (use Invoke) | Oracle ATP (wallet + password) | All 31 write stored-procedure calls | **Created in project, test passed** |
| `QSPARK WRITE TRIGGER` | Trigger | REST | Trigger on all 8 integrations | **Created in project** |
| `QSPARK ORDS` | Invoke | REST | Slot-availability child calls ORDS GET | **Created in project, test passed** |

`QSPARK ORDS`: Base URI `https://ga97be9115f23e9-moviestreamworkshop.adb.ap-mumbai-1.oraclecloudapps.com/ords/nov_2026_batch/qsparking/api/v3/`, Basic Authentication, username `NOV_2026_BATCH`. Resource path is per operation, not on the connection. No email/SMTP connection. Standalone `QSPARK GET TRIGGER` stays untouched.

## Wrapper status: VALID (2026-11-20)

`oracle/10_oic_write_wrappers.sql` compiled successfully in `NOV_2026_BATCH`; PACKAGE and PACKAGE BODY both `VALID`. 31 procedures. Converter fixes applied at source: `ERROR KEY NULL`→`NULL ON ERROR`, `DUP_VAL_ON INDEX`→`DUP_VAL_ON_INDEX`, stray `END IF;` removed, `JSON_OBJECT(... RETURNING CLOB)` assignments → `err()` helper.

## Trigger parameter contract (all 31 write operations)

Every wrapper signature: `p_dummy IN NUMBER DEFAULT 0`, `p_actor_id IN NUMBER`, `p_path IN CLOB`, `p_payload IN CLOB`, `p_token IN VARCHAR2 DEFAULT NULL`, `p_json OUT CLOB`.
- `p_dummy` = 0. `p_actor_id` = `X-QSPARK-Actor-Id`. `p_token` = internal token (login only).
- `p_path` = JSON of path params, e.g. `{"ref":"QSP..."}`, `{"user_id":5}`. Declare each template param in the REST trigger wizard.
- `p_payload` = raw JSON request body. `p_json` = response body verbatim (do not transform).
- Business identifiers: `actor_id`, `booking_ref`, `operation`. Keep every operation synchronous.
- Global fault handler per integration returns `{"code":500,"error":"..."}`; never leak stack traces, passwords or tokens.

## Integrations — final count: 8

### A. Six pass-through integrations (31 write operations)

GETs are excluded, except the one microservice child in section B.

#### 1. `QSPARK_AUTH_V1` — 2 operations

| Operation | Verb / resource | Wrapper procedure |
|---|---|---|
| `login` | POST `/auth/login` | `sp_login` |
| `profile_update` | PATCH `/auth/me` | `sp_profile_update` (headers: `X-QSPARK-Actor-Id`, `X-QSPARK-Internal-Token`) |

#### 2. `QSPARK_BOOKING_WRITES_V1` — 5 operations

| Operation | Verb / resource | Wrapper procedure |
|---|---|---|
| `booking_hold` | POST `/bookings/hold` | `sp_booking_hold` |
| `booking_confirm` | POST `/bookings/{ref}/confirm` | `sp_booking_confirm` |
| `booking_cancel` | POST `/bookings/{ref}/cancel` | `sp_booking_cancel` |
| `booking_qr_scan` | POST `/qr/scan` | `sp_booking_qr_scan` |
| `admin_qr_scan` | POST `/admin/qr/scan` | `sp_admin_qr_scan` |

QR **generate** stays a GET on ORDS and is not an OIC operation.

#### 3. `QSPARK_ADMIN_USERS_V1` — 4 operations

| Operation | Verb / resource | Wrapper procedure |
|---|---|---|
| `admin_user_create` | POST `/admin/users` | `sp_admin_user_create` |
| `admin_user_update` | PUT `/admin/users/{id}` | `sp_admin_user_update` |
| `admin_user_delete` | DELETE `/admin/users/{id}` | `sp_admin_user_delete` |
| `admin_user_wallet_adjust` | POST `/admin/users/{id}/wallet-adjustments` | `sp_admin_user_wallet_adjust` |

#### 4. `QSPARK_ADMIN_CONFIG_V1` — 6 operations

| Operation | Verb / resource | Wrapper procedure |
|---|---|---|
| `admin_slot_control` | PATCH `/admin/slots/{id}/control-status` | `sp_admin_slot_control` |
| `admin_floor_update` | PUT `/admin/master/floors/{id}` | `sp_admin_floor_update` |
| `admin_slot_status` | PUT `/admin/master/slots/{id}/status` | `sp_admin_slot_status` |
| `rule_create` | POST `/admin/cancellation-rules` | `sp_rule_create` |
| `rule_update` | PUT `/admin/cancellation-rules/{id}` | `sp_rule_update` |
| `rule_delete` | DELETE `/admin/cancellation-rules/{id}` | `sp_rule_delete` |

#### 5. `QSPARK_SUPER_ADMIN_ADMINS_V1` — 4 operations

| Operation | Verb / resource | Wrapper procedure |
|---|---|---|
| `super_admin_create` | POST `/super-admin/admins` | `sp_super_admin_create` |
| `super_admin_update` | PUT `/super-admin/admins/{id}` | `sp_super_admin_update` |
| `super_admin_delete` | DELETE `/super-admin/admins/{id}` | `sp_super_admin_delete` |
| `super_admin_status` | PATCH `/super-admin/admins/{id}/status` | `sp_super_admin_status` |

#### 6. `QSPARK_SUPER_ADMIN_INFRA_V1` — 10 operations

| Operation | Verb / resource | Wrapper procedure |
|---|---|---|
| `super_user_wallet_adjust` | POST `/super-admin/users/{id}/wallet-adjustments` | `sp_super_user_wallet_adjust` |
| `floor_create` | POST `/super-admin/floors` | `sp_floor_create` |
| `floor_update` | PUT `/super-admin/floors/{id}` | `sp_floor_update` |
| `floor_delete` | DELETE `/super-admin/floors/{id}` | `sp_floor_delete` |
| `slot_create` | POST `/super-admin/floors/{id}/slots` | `sp_slot_create` |
| `slot_update` | PUT `/super-admin/slots/{id}` | `sp_slot_update` |
| `slot_delete` | DELETE `/super-admin/slots/{id}` | `sp_slot_delete` |
| `super_booking_cancel` | POST `/super-admin/bookings/{ref}/cancel` | `sp_super_booking_cancel` |
| `session_timeout_update` | PATCH `/system/super-admin/session` | `sp_session_timeout_update` |
| `system_status_update` | PATCH `/system/super-admin/system/status` | `sp_system_status_update` |

### B. Booking microservice — 2 more integrations

#### 7. `QSPARK_SLOTS_READ_V1` — 1 child operation

| Operation | Verb / resource | Data source |
|---|---|---|
| `slots_available` | GET `/slots/availability` (query `floor_id`, `vehicle_type_id`) | `QSPARK ORDS` → `GET api/slots/availability` |

This is the only GET integration in OIC. It is a child of the booking microservice, not a public replacement for the ORDS read path. It maps the ORDS response to a small slot list for the parent.

#### 8. `QSPARK_BOOKING_FLOW_V1` — 1 parent trigger

| Trigger | Verb / resource | Child steps |
|---|---|---|
| `book_slot` | POST `/bookings/orchestrate` | `QSPARK_SLOTS_READ_V1` → `QSPARK_BOOKING_WRITES_V1` |

Scopes and error handling:
- Two scopes only: `get` and `book`. Each has its own fault handler.
- An error in either child bubbles to the parent global scope, which stops the flow and returns `{code, step, error}`.
- Each scope fault handler calls the shared CEH (`COMMON_ERROR_HANDLER` V1.0.1, `POST .../ceh/QSPARK`) with `errorCode`, `errorMessage`, `user`, `instance_id`; CEH owns the downstream email/log, so no `notify` or email step is added here.
- No notify scope, no email logic; the frontend shows its own confirmation message.
- Open decision: hold+confirm in one atomic PL/SQL procedure, or saga compensation.

## Multiverb capacity

Max 11 operations per REST trigger. Pass-through load: `2 / 5 / 4 / 6 / 4 / 10` = 31. `QSPARK_SUPER_ADMIN_INFRA_V1` has 1 spare. The microservice parent and slots child have 1 operation each. Business identifiers required: `actor_id`, `booking_ref`, `operation`.

## Totals

| Item | Count |
|---|---:|
| Projects | 1 |
| Connections | 3 |
| Integrations | 8 |
| Multiverb REST operations | 31 |
| Microservice GET operations in OIC | 1 |
| Orchestration triggers | 1 |
| Total OIC operations | 33 |
| Wrapper procedures | 31 |
| OIC GET integrations serving Flask directly | 0 |
| ORDS read handlers kept | 57 templates / 70 handlers |

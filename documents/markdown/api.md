# QSPARK API Documentation

All endpoints return JSON. Session-cookie authentication (`POST /api/auth/login`).
Roles are read from the database (`users.role`) — never from the client.
Error shape: `{"error": "<message>", "code": <http_status>}`.

Roles: `CUSTOMER`, `ADMIN`, `SUPER_ADMIN`. "Admin+" means ADMIN or SUPER_ADMIN.

## CSRF (all state-changing routes)

Every `POST`, `PUT`, `PATCH` and `DELETE` requires a valid CSRF token; `GET`/`HEAD`/`OPTIONS` do not.

- Send it as `X-CSRFToken: <token>`, or as a `csrf_token` form field for HTML `<form>` posts.
- Get it from the `csrf-token` meta tag on any rendered page (`<meta name="csrf-token" content="…">`). `QS` in `src/static/js/core/api.js` reads it automatically.
- Tokens are bound to the session and do not expire on their own. Authenticated pages clear the session after `SESSION_TIMEOUT` seconds (1800 in `.env.example`) from login, or after the same period without a page request. API routes check for a session cookie only, so an expired session is cleared on the next page load.
- Rejection: HTTP 400, `{"error": "Your form session expired or the security token is missing. Reload the page and try again.", "code": 400, "csrf": true}`. No endpoint is exempt.
- The exception is the test suite: the shared pytest fixture sets `WTF_CSRF_ENABLED = False`; `tests/test_security.py` exercises tokens with CSRF enabled.

---

## ORDS proxy layer (Flask → Oracle `NOV_2026_BATCH`)

All data routes (`/api/bookings/*`, `/api/admin/*`, `/api/slots/*`, `/api/super-admin/*`, `/api/system/*`, `/api/qr/scan`) are proxied from Flask to ORDS via `src/services/ords.py` (`ords_get`/`ords_post`/`ords_put`/`ords_delete`). ORDS returns HTTP 200 with a `code` key in the JSON body; `ords_response()` maps `code` to the real HTTP status and sorts every timestamped collection newest-first before responding. Identity (`?actor_user_id=` / `?actor_role=`) is injected from the Flask session on every proxied call. `GET /api/bookings/{ref}/ticket.png` fetches the booking through `ords_get()` but renders its PNG locally in Flask; `/ticket.jpg` remains as a compatibility alias for the same bytes.

**List ordering:** every timestamped list returned by `ords_response()` is newest-first. A row's recency is the latest of `created_at`, `updated_at`, `entry_time`, `exit_time`, `scan_time` and `booked_from`; rows without a recognised timestamp keep their source order. This covers booking lists, `events[]` scan history, wallet/ledger lists, audit rows and any other timestamped collection, so the customer, Admin and Super Admin interfaces all show the latest booking or scan first. Three untimestamped lists have explicit business hierarchies: `/api/admin/floors`, `/api/admin/master/floors` and `/api/slots/floors` return `B1, B2, B3, B4, OICF1, OICF2` (then any other code); `/api/admin/cancellation-rules` and its `/api/admin/master/*` alias put active rules first and then sort by `rule_code`; `/api/admin/users` and its master alias rank `ACTIVE`, then `PENDING`/`BLOCKED`, then `DELETED`, with recognised timestamps newest-first inside each rank. The Customers status dropdown maps both `PENDING` and `BLOCKED` to its Pending option.

**V3 implementation (cutover 26 Nov 2026):** GET endpoints stay on ORDS unchanged; slot availability `QSPARK_SLOTS_READ_V1` remains the booking microservice child. The same Flask write functions choose `ORDS` or `OIC` from `qspark_system_settings.WRITE_BACKEND` (default `ORDS`, env `WRITE_BACKEND` hard override, invalid/missing fails closed, resolved once per request). Login/re-auth, page access, system status and the write-backend toggle itself always stay on ORDS for recovery. Other `POST/PUT/PATCH/DELETE` calls use the 31 pass-through operations on `INT03`–`INT08`; `INT01` is not called from Flask. JSON and status contracts are unchanged. No notify/email scope exists; the frontend shows its own confirmation message. See `VERSION 3.0/GOAL V.3.0.md` and `VERSION 3.0/OIC-INTEGRATION-MAP.md`.

**Flask-only routes:** `auth/login` (verifies the scrypt hash returned by ORDS `api/auth/login`), `auth/logout`, `auth/session/end`, `auth/me` (cookie + ORDS), `qr/generate` (PNG bytes; booking data from ORDS), the CSV exports (built from ORDS JSON).

**OIC response contract (V3):** every pass-through write returns `{"data": "<JSON string>"}`; `src/services/oic.py` unwraps it with `json.loads` and preserves business `code` values inside the body. Requests use OAuth `client_credentials` (`OIC_TOKEN_URL`, `OIC_CLIENT_ID`, `OIC_CLIENT_SECRET`, `OIC_SCOPE`) with a cached bearer token, one retry on HTTP 401, `X-QSPARK-Actor-Id` when an actor exists and `X-QSPARK-Internal-Token` where required; `actor_role` is never forwarded. No-body operations send neither a body nor `Content-Type`. `sp_login` is not called from Flask; re-auth stays on ORDS so the hash can be verified locally. INT02 `QSPARK_SLOTS_READ_V1` is the **one exception** — as an internal MSA child it returns the flat slot wrapper directly, with no `data` envelope. INT01's activated trigger returns `{"message":"<JSON string>"}` on success and `{code,step,message}` on a scope fault, and is not used by Flask. IAM rejects client credentials in the form body with `401`; it requires HTTP Basic client auth plus `scope` in the form body. The grant type is still `client_credentials`; only the credential delivery differs.

**Verified OIC endpoint — INT07 `QSPARK_ADMIN_USERS_V1` (2026-11-23):** base `https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_ADMIN_USERS_V1/1.0`. OIC trigger auth: `basicAuthentication` (OIC service user); not the internal token. Every operation requires header `X-QSPARK-Actor-Id: <real active QSPARK_USERS.user_id>`; tests used `1` (`pawan.simha`, `SUPER_ADMIN`). Paths: `POST /admin/users` body `{full_name,email,phone,gender,company_name,username,password_hash}`; `PUT /admin/users/{user_id}` body `{full_name,email,phone,gender,company_name,account_status}`; `DELETE /admin/users/{user_id}` no body; `POST /admin/users/{user_id}/wallet-adjustments` body `{amount,description}`. All return HTTP 200 from OIC with `{"data":"<JSON string>"}`; business codes/errors are inside the string. `DELETE` is a soft delete: the row remains with `account_status='DELETED'`.

**Verified OIC endpoint — INT06 `QSPARK_AUTH_V1` (2026-11-23):** base `https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_AUTH_V1/1.0`. OIC trigger auth: `basicAuthentication`. `POST /auth/login` body `{username,password}` requires header `X-QSPARK-Internal-Token` (actor id not needed); returns the full user object and never `password_hash`. `PATCH /auth/me` body `{full_name,email,phone,gender,company_name}` requires both `X-QSPARK-Internal-Token` and `X-QSPARK-Actor-Id: <real active user_id>`; gender accepts `MALE|FEMALE|OTHER|PREFER_NOT_TO_SAY`; empty string means "field not supplied". Both return HTTP 200 with `{"data":"<JSON string>"}`; a bad/missing token returns the business error `{"data":"{\"code\":403,\"error\":\"Forbidden\"}"}`. Verified in the OIC Test console (login and profile update) with actor `1`. The `/auth/me` resource path must have no trailing space — a saved `/auth/me ` makes OIC return 404 `Resource[/auth/me] not found`.

**Verified OIC endpoint — INT02 `QSPARK_SLOTS_READ_V1` (2026-11-23):** base `https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/SLOTS_AVAILABLE/1.0`, resource `GET /slots/availability`, query params `floor_id` and `vehicle_type_id`, header `X-QSPARK-Actor-Id: <active user_id>`. Activated prefix is `SLOTS_AVAILABLE`. OIC trigger auth: `basicAuthentication`. Response is HTTP 200 with the **flat wrapper** `{"items":[{slot_id,slot_number,floor_id,vehicle_type_id,control_status,status,floor_code,floor_status,vehicle_type,hourly_rate,overstay_rate,color}],"floor_id":..,"vehicle_type_id":..,"total":..}` — not the `{"data":...}` envelope used by write integrations. Verified with `floor_id=1&vehicle_type_id=2` → `total:24`, 24 items all of vehicle type 2. The ORDS handler behind it was redeployed to return this wrapper, honour `vehicle_type_id`, and supply `floor_status`/`color`; the Flask route still re-wraps the response for its own pages.

**Verified OIC endpoint — INT03 `QSPARK_BOOKING_WRITES_V1` (2026-11-23):** base `https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_BOOKING_WRITES_V1/1.0`. OIC trigger auth: `basicAuthentication`; every operation requires `X-QSPARK-Actor-Id: <active user_id>`. All responses are HTTP 200 `{"data":"<JSON string>"}`; business errors (for example 409 overlap, 404 unknown ref) are inside the string.
- `POST /bookings/hold` — body `{slot_id,vehicle_number,vehicle_format,booked_from,booked_until}`, requires `Content-Type: application/json`; returns a `HELD` booking with `booking_reference` and `estimated_amount`.
- `POST /bookings/{ref}/confirm` — **no request payload**: send no body and no `Content-Type`. Returns `CONFIRMED`, `amount_debited`, `new_wallet_balance`, `qr_generated:true`.
- `POST /bookings/{ref}/cancel` — **no request payload**: send no body and no `Content-Type`. Returns `CANCELLED`, `refund_amount`, `penalty_amount`, `net_credit`, `new_wallet_balance`.
- `POST /qr/scan` — body `{booking_reference,scan_method}` with `Content-Type: application/json`; first scan `ENTRY`, second `EXIT`, later scans rejected.
- `POST /admin/qr/scan` — body `{booking_reference,scan_method}`, `scan_method:"MANUAL"`; same ENTRY/EXIT response shape inside `data`.

**Verified OIC endpoint — INT08 `QSPARK_SUPER_ADMIN_ADMINS_V1` (2026-11-25):** base `https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_SUPER_ADMIN_ADMINS_V1/1.0`. OIC trigger auth: `basicAuthentication`; every operation requires `X-QSPARK-Actor-Id: <active user_id>`. All responses are HTTP 200 `{"data":"<JSON string>"}`.
- `POST /super-admin/admins` — body `{full_name,email,phone,gender,company_name,username,password_hash}`; all four of `full_name`, `phone`, `username`, `password_hash` are required.
- `PUT /super-admin/admins/{user_id}` — body with any of `{full_name,email,phone,gender,company_name}`; only supplied fields change.
- `PATCH /super-admin/admins/{user_id}/status` — body `{account_status}` with `account_status` in `ACTIVE|PENDING|SUSPENDED|DELETED`.
- `DELETE /super-admin/admins/{user_id}` — no body; soft delete sets `account_status='DELETED'`.
- Update, status and delete only accept `ADMIN` rows; a `SUPER_ADMIN` id returns business 403. `user_id` in every path is the numeric id returned by create, not `admin_id`.

**Verified OIC endpoint — INT05 `QSPARK_ADMIN_CONFIG_V1` (2026-11-25):** base `https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_ADMIN_CONFIG_V1/1.0`. OIC trigger auth: `basicAuthentication`; header `X-QSPARK-Actor-Id: 1`. All responses HTTP 200 `{"data":"<JSON string>"}`.
- `POST /admin/cancellation-rules` — body `{rule_code,rule_name,min_hours_before,max_hours_before,is_no_show,refund_percent,penalty_percent,description,is_active}`; returns `rule_id` and `Rule created`. Duplicate `rule_code` is a business error inside `data`.
- `PUT /admin/cancellation-rules/{rule_id}` — body with any create fields; returns the updated rule.
- `DELETE /admin/cancellation-rules/{rule_id}` — no body; soft delete sets `is_active=0`, returns `Rule deactivated`.
- `PUT /admin/master/slots/{slot_id}/status` — body `{control_status}` with `ACTIVE|MAINTENANCE|ADMIN_RESERVED|INACTIVE`.
- `PATCH /admin/slots/{slot_id}/control-status` — same `control_status` values; `MAINTENANCE`/`INACTIVE` return business 409 when the slot has a HELD/CONFIRMED booking.
- `PUT /admin/master/floors/{floor_id}` — body `{floor_status}` with `OPEN|CLOSED|INACTIVE`.

**Verified OIC endpoint — INT04 `QSPARK_SUPER_ADMIN_INFRA_V1` (2026-11-25):** base `https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_SUPER_ADMIN_INFRA_V1/1.0`. OIC trigger auth: `basicAuthentication`; header `X-QSPARK-Actor-Id: 1`. Responses HTTP 200 `{"data":"<JSON string>"}`.
- `POST /super-admin/users/{user_id}/wallet-adjustments` body `{amount,description}` (non-zero; negative reverses).
- `POST /super-admin/floors` body `{floor_code}`; `PUT /super-admin/floors/{floor_id}` body `{floor_status,floor_code}`; `DELETE /super-admin/floors/{floor_id}` no body, soft delete, 409 when bookings exist.
- `POST /super-admin/floors/{floor_id}/slots` body `{slot_number,vehicle_type_id}`; `PUT /super-admin/slots/{slot_id}` body `{slot_number,vehicle_type_id,control_status}`; `DELETE /super-admin/slots/{slot_id}` no body, soft delete. Slot `MAINTENANCE`/`INACTIVE` and slot/floor delete return 409 with active bookings.
- `POST /super-admin/bookings/{ref}/cancel` no body — cancels HELD/CONFIRMED, returns `refund_amount`, posts refund and revenue reversal; a second cancel returns business 409.
- `GET /system/super-admin/session` → `{idle_timeout_minutes, absolute_max_minutes, updated_at}` (defaults to 20 and 20 when the setting row is absent). ORDS handler added to `oracle/08c_ords_writes.sql` on 2026-11-30; it existed in the live module earlier but had no script.
- `PATCH /system/super-admin/session` body `{idle_timeout_minutes}` (5,10,15,20); `PATCH /system/super-admin/system/status` body `{system_status}` (`ONLINE|OFFLINE`). The stored idle setting is admin/audit metadata; Flask page sessions use `SESSION_TIMEOUT` from `.env` and do not read this row.
- `GET /system/super-admin/audit-log` — read-only list of the latest 20 system-control audit rows (see "System control" below); deployed with `oracle/12_audit_log.sql`.
- Template parameter names are `user_id`, `floor_id`, `slot_id`, `ref` — not `{id}`. No-body operations send no body and no `Content-Type`.

The Flask runtime switch now maps these INT04 operations, except the system-control writes listed under "System control", which stay on ORDS.

**External fault dependency — Common Error Handler (org-provided):** `POST https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/INTEGRATION_CEH/COMMON_ERROR_HANDLER/1.0/ceh/{app-name}`; QSPARK app-name `QSPARK` (case-sensitive). Request V1.0.1: `{"errorCode":"ERR-1001","errorMessage":"...","user":"...","instance_id":"XYZ12345"}`; response `{"status":"SUCCESS","message":"Error logged"}`. Logs are in `common_error_log` (`select * from common_error_log order by error_id desc fetch first 5 rows only;` — there is no `created_at` column). App name `QSPARK` was confirmed on 2026-11-24 (rows 87/88); map it as a literal, not from the fault errorCode. On 2026-11-25 the CEH owner reconfigured the recipient, and a forced INT01 `book` fault delivered an email to `pawan.simha@conneqtiongroup.com` with App Name `QSPARK` and code `406` — end-to-end email delivery is confirmed. INT01 fault handlers call CEH and return `{code,step,message}` — the trigger response has no `Error` field. It is not a Flask route and adds no email step to QSPARK. `instance_id` comes from `Integration Metadata → Runtime Details → Instance ID` (`$self/nsmpr1:metadata/nsmpr1:runtime/nsmpr1:instanceId`) in all three INT01 CEH maps, verified in log rows 130/131; see open question Q9.

**Route count (historical Flask-route decomposition):** `app.url_map` reports **74** method+path pairs — 11 stay in Flask, 63 become ORDS handlers. **Verified live ORDS inventory (2026-11-30):** module `qsparking.api.v3` has **59 templates / 73 handlers** (base path `ords/nov_2026_batch/qsparking/api/v3/`). The repo scripts define **57 templates / 71 handlers** — the two live-only extras are unused `health` and `system-status` probe templates with one GET handler each; they have no Flask caller and no repo script. The 10 `probe8`–`probe17` debug templates/handlers were deleted earlier; product endpoints were untouched. Most handlers call `qspark_json` (which uses `OWA_UTIL.mime_header('application/json', TRUE)`), but three read handlers are `json/collection` with inline SQL in the live module: `GET slots`, `GET api/slots/floors`, `GET api/admin/master/slots`. Their SQL was captured on 2026-11-30; `oracle/08b_ords_reads.sql` still defines the equivalent `plsql/block` versions. Live standalone PL/SQL totals 16 procedures and 5 functions; `QSPARK_OIC_WRITE` exposes 31 public procedures and has 2 private helpers (`j`, `err`). Of the 73 live handlers, 71 are product handlers and 2 belong to the unused probes. Handler existence is verified here; per-handler live execution is not.

**Resolved 555s:** The following handlers were returning ORDS 555 until `oracle/08c_ords_writes.sql` and `oracle/08b_ords_reads.sql` fixes were applied:

| Handler | Bug | Fix |
|---|---|---|
| `POST /api/bookings/hold` | `EXTRACT(HOUR FROM CAST(... AS DATE))` — `EXTRACT(HOUR` needs a `TIMESTAMP`, not `DATE` | Removed redundant `CAST(... AS DATE)`, now `EXTRACT(HOUR FROM v_from)` |
| `POST /api/qr/scan`, `POST /api/admin/qr/scan` | `CAST(x AS TIMESTAMP(0))` — precision not allowed in `CAST` | Changed to `CAST(x AS TIMESTAMP)` |
| `GET /api/bookings/:ref` | Extra `)` in scalar-subquery `RETURNING CLOB` | Removed trailing `))` |
| `GET /api/admin/reports/occupancy` | Extra `)` after inline view `ORDER BY` | Removed trailing `)` |
| `GET /api/super-admin/analytics/floor-heatmap` | Extra `)` after inline view `ORDER BY` | Removed trailing `)` |
| `?actor_role=` privilege-escalation | Query param `?actor_role=SUPER_ADMIN` trusted from client; now derived from `qspark_users` row | Removed `v_role := NVL(:actor_role, 'CUSTOMER')` from DECLARE; role derived from DB row |

**Re-running ORDS scripts:** `oracle/08a_ords_helpers.sql` → `08b_ords_reads.sql` → `08c_ords_writes.sql` **as a set**. `08a` alone recreates its 53 templates and cascades away all handlers (they go 404 until `08b`+`08c` are re-run).

---

## Authentication

### POST /api/auth/login
- Roles: public
- Body: `{"username": "cust1", "password": "..."}` (also accepts form data)
- 200: `{"user": {user_id, username, email, full_name, role, wallet_balance, phone}}` (session cookie set; there is no bearer token)
- 400 missing fields, 401 invalid credentials
- Requires a CSRF token (all POSTs do). Failed attempts are logged with the username and remote address, never the password.

### POST /api/auth/logout
- Roles: any authenticated
- HTML form post: 302 → `/login`; JSON request: 200 `{"message": "Logged out"}`
- 400 without a CSRF token, 401 if not logged in

### GET /api/auth/me
- Roles: any authenticated
- 200: current user object (wallet refreshed from DB); 401 otherwise

---

## Shared customer booking APIs
Available to CUSTOMER, ADMIN and SUPER_ADMIN.

### GET /api/slots/floors
- Roles: public
- 200: `{"items": [{floor_id, floor_code, floor_status, total_slots, available_slots}]}` (live state; inactive floors omitted)

### GET /api/slots/vehicle-types
- Roles: public
- 200: `{"items": [{vehicle_type_id, type_name, hourly_rate, overstay_rate, is_active}]}` (active only)

### GET /api/slots/availability
- Roles: public
- Query: `floor_id` (optional), `vehicle_type_id` (optional)
- 200: `{"items": [{slot_id, slot_number, floor_id, vehicle_type_id, control_status, status, floor_code, floor_status, vehicle_type, hourly_rate, overstay_rate, color}], floor_id, vehicle_type_id, total}`
- `status` is live: AVAILABLE | RESERVED | OCCUPIED | MAINTENANCE | INACTIVE. `control_status` is the stored state.

### GET /api/slots/{slot_id}
- Roles: public
- 200: slot object with live `status`; 404 not found

### POST /api/bookings/hold
- Roles: any authenticated (CUSTOMER/ADMIN/SUPER_ADMIN)
- Body: `{slot_id, vehicle_number, vehicle_format (std1|std2|std3|bhr, default std1), booked_from, booked_until, user_id?}`
- `user_id` is honoured only for ADMIN/SUPER_ADMIN (booking on behalf of a registered customer).
- 201: `{booking_reference, user_id, slot_id, slot_number, vehicle_type, vehicle_number, booked_from, booked_until, duration_hours, hourly_rate, estimated_amount, booking_status:"HELD", hold_expires_at, message}`
- Errors: 400 invalid/validation, 401, 403 inactive, 404 slot, 409 slot unavailable/overlap/duplicate vehicle, 503 system offline

### POST /api/bookings/{booking_reference}/confirm
- Roles: booking owner (any role)
- 200: `{booking_reference, booking_status:"CONFIRMED", amount_debited, new_wallet_balance, qr_generated:true, message}`
- Errors: 401, 403 not owner, 404, 402 insufficient wallet, 409 not HELD/expired, 503 offline

### GET /api/bookings/{booking_reference}
- Roles: owner or Admin+
- 200: booking + `events[]`; 403 not owner, 404

### GET /api/bookings/{booking_reference}/ticket.png
- Roles: booking owner or Admin+
- 200: `image/png` — deterministic 2160×3000 PNG (720×1000 logical, 3× scale) with transparent rounded corners, rendered from the live ORDS booking; `Cache-Control: private, no-store`. Same bytes are used on screen and for download.
- `/ticket.jpg` is a compatibility alias returning the same PNG bytes.
- `?download=1` adds `Content-Disposition: attachment; filename="QSPARK_Ticket_<ref>.png"`; no query parameter is needed for display.
- CONFIRMED bookings embed a genuine QR encoding the opaque reference; other statuses show a text placeholder instead of a QR.
- Errors: 401, 403 not owner, 404, 502 ORDS unavailable

### GET /api/bookings/my
- Roles: any authenticated
- 200: `{"items": [booking...]}` for the current user only; each row includes `has_entered` (open ENTRY event without EXIT)

### PATCH /api/auth/me
- Roles: any authenticated
- Body: any of `{full_name, phone (10 digits), gender, company_name}`; role, wallet and status are not writable here
- 200: updated user object; 400 invalid/no fields; 500 on write failure

### POST /api/bookings/{booking_reference}/cancel
- Roles: booking owner
- 200: `{booking_reference, booking_status:"CANCELLED", refund_amount, penalty_amount, net_credit, new_wallet_balance, message}`
- Errors: 401, 403, 404, 409 not cancellable / vehicle entered

### GET /api/bookings/wallet/transactions/me
- Roles: any authenticated
- 200: `{wallet_balance, transactions:[...]}`

---

## Admin APIs (ADMIN + SUPER_ADMIN)

### GET /api/admin/floors
- 200: `{"items": [{floor_id, floor_code, floor_status, total_slots, available_slots, occupied_slots}]}` (live state)

### GET /api/admin/vehicle-types
- 200: `{"items": [{vehicle_type_id, type_name, hourly_rate, overstay_rate, is_active}]}`

### GET /api/admin/slots?floor_id=
- 200: `{"items": [{slot_id, slot_number, floor_id, vehicle_type_id, control_status, status, floor_code, vehicle_type, occupant}], total}` where `occupant` is null for free slots, else `{booking_reference, full_name, username, vehicle_number, booked_from, booked_until, booking_status, entry_time}`
- Compatibility aliases (same handlers, kept working):
  - `GET /api/admin/master/floors`
  - `GET /api/admin/master/vehicle-types`
  - `GET /api/admin/master/slots`
  - `GET /api/admin/master/users`
  - `GET /api/admin/master/cancellation-rules`
  - `PUT /api/admin/master/floors/{floor_id}` — body `{floor_status}`; same as `PUT /api/super-admin/floors/{floor_id}`
  - `PUT /api/admin/master/slots/{slot_id}/status` — body `{control_status}`; same as `PATCH /api/admin/slots/{slot_id}/control-status`

### GET /api/admin/dashboard
- 200: `{total_slots, available_slots, reserved_slots, occupied_slots, maintenance_slots, total_revenue, active_users}`

### GET /api/admin/bookings
- Query: `date_from, date_to, status, floor, vehicle_type, user_search`
- 200: `{"items":[...], "total": n}`

### POST /api/admin/users
- Registers a walk-in customer. Body: `{full_name, phone, gender?, company_name?, email?, username?}`
- 201: `{user_id, username, message}`; 400, 409 duplicate
- Created customers are `PENDING` with no password and cannot log in; walk-ins are staff-managed and Admin books on their behalf (confirmed 26 Nov 2026). No activation endpoint exists.

### GET /api/admin/users
- 200: `{"items":[...]}` (no password_hash)

### GET /api/admin/users/{user_id}
- 200 user object; 404

### PUT /api/admin/users/{user_id}
- Admin can update CUSTOMER accounts only. Body: any of full_name, phone, email, gender, company_name, username, account_status
- 200; 403 if target is admin (unless SUPER_ADMIN), 404

### DELETE /api/admin/users/{user_id}
- Soft delete (account_status = DELETED)
- 200; 403 target admin, 404

### POST /api/admin/users/{user_id}/wallet-adjustments
- Body: `{amount (non-zero), description?}`
- 200: `{user_id, previous_balance, new_balance, adjustment}`
- 400 negative result, 403 non-customer target (unless SUPER_ADMIN), 404

### GET /api/admin/users/{user_id}/wallet
- 200: `{user_id, wallet_balance, transactions:[...]}`

### PATCH /api/admin/slots/{slot_id}/control-status
- Body: `{control_status: ACTIVE|ADMIN_RESERVED|MAINTENANCE}`
- 200: `{slot_id, control_status}`
- 409 if slot booked/occupied; 404

### GET /api/admin/cancellation-rules
- 200: `{"items":[...]}`

### POST /api/admin/cancellation-rules
- Body: `{rule_code, rule_name, min_hours_before?, max_hours_before?, is_no_show?, refund_percent, penalty_percent, description?, is_active?}`
- 201: `{rule_id, message}`

### PUT /api/admin/cancellation-rules/{rule_id}
- 200; 404

### DELETE /api/admin/cancellation-rules/{rule_id}
- Deactivates (is_active=0); 200; 404

### POST /api/admin/qr/scan
- Alias of `POST /api/qr/scan` (see below)

### GET /api/admin/reports/occupancy
- Query: `date_from, date_to` (`YYYY-MM-DD`, optional)
- Per floor: `total_slots` = all slots on the floor, `occupied_slots` = slots currently `RESERVED` or `OCCUPIED`; `occupancy_percent = round(100 × occupied / total, 2)`.
- Date filter keeps floors having at least one booking whose `booked_from` date is in range; unfiltered = all floors. No hourly rows exist despite the `floor_heatmaps` key.
- 200: `{floor_heatmaps:[{floor_code, floor_status, total_slots, occupied_slots, occupancy_percent}], date_from, date_to}`

### GET /api/admin/reports/revenue
- Query: `date_from, date_to`
- Revenue collections grouped by floor. `total_revenue` = sum of `revenue_collections.amount`; `net_revenue` = same with `REFUND_REVERSAL` negated; `grand_total` = sum of all collection amounts including reversals. Date filter uses `revenue_collections.created_at`; there is no booking-status filter in this handler.
- 200: `{floor_revenue:[{floor_code, booking_count, total_revenue, net_revenue}], grand_total, date_from, date_to}`

### GET /api/admin/reports/revenue-summary
- Roles: SUPER_ADMIN
- Groups `revenue_collections` by `collection_type`; date filter uses `DATE(created_at)`. `REFUND_REVERSAL.total_amount` is positive and is subtracted from gross collections to get net revenue.
- 200: `{revenue_summary:[{collection_type, count, total_amount}]}`

### GET /api/admin/reports/revenue-download
### GET /api/admin/reports/revenue-download.pdf
- Roles: SUPER_ADMIN
- Query: `date_from, date_to` (`YYYY-MM-DD`, optional). Defaults to the current calendar month (first day to today). Malformed dates and reversed ranges return 400.
- Both formats are rendered from one shared, ORDS-backed dataset built with the same date filter used by revenue summary, revenue by floor, analytics revenue and date-filtered admin bookings. Financial values are calculated server-side; no wallet-history calls are made. The report is two pages for normal data (a third is allowed only for genuine overflow), with the same repeating `#0F172A` logo band plus aspect-preserved `Login.webp` wave band on both formats, a visible gross-minus-refunds reconciliation line, and a note that collection/summary rows use `created_at` while floor, vehicle and daily analytics use `booked_from`.
- 200 DOCX: MIME type `application/vnd.openxmlformats-officedocument.wordprocessingml.document`; filename `QSPARK_Revenue_Report_<date_from>_to_<date_to>.docx`.
- 200 PDF: MIME type `application/pdf`; filename `QSPARK_Revenue_Report_<date_from>_to_<date_to>.pdf`. Rendered locally with ReportLab and bundled Inter fonts; no external conversion service.
- 400: `{error, code:400}` for invalid dates. 502: `{error, code:502}` when an ORDS source fails or the PDF renderer cannot start.

### GET /api/admin/reports/occupancy-csv
### GET /api/admin/reports/revenue-csv
- Roles: SUPER_ADMIN
- 200: `text/csv` attachment (occupancy: floor totals; revenue: floor rows from `/api/admin/reports/revenue`)

---

## QR scanning

### POST /api/qr/generate
- Roles: booking owner or Admin+
- Body: `{booking_reference}`
- 200: `{booking_reference, qr_base64, qr_data}`; 409 not confirmed, 403, 404

### POST /api/qr/scan
- Roles: Admin+ or booking owner
- Body: `{booking_reference, scan_method?: QR|MANUAL}`
- 200 ENTRY: `{action:"ENTRY", ...}`
- 200 EXIT: `{action:"EXIT", overstay_hours, overstay_amount, ...}` (overtime settled atomically)
- 409 `{action:"EXIT_BLOCKED", ...}` when overtime unaffordable; 409 duplicate/already exited; 403; 404

---

## Super Admin APIs (SUPER_ADMIN only)

### Admins
- POST `/api/super-admin/admins` — body `{full_name, phone, username, password, email?, gender?, company_name?}` → 201 `{user_id, admin_id, message}`
- GET `/api/super-admin/admins` → `{items:[{user_id, admin_id, full_name, phone, email, gender, company_name, username, account_status, wallet_balance, created_at}]}`
- GET `/api/super-admin/admins/{user_id}` → admin object; 404
- PUT `/api/super-admin/admins/{user_id}` — update admin fields; 200
- DELETE `/api/super-admin/admins/{user_id}` — soft delete; 200
- PATCH `/api/super-admin/admins/{user_id}/status` — body `{account_status: ACTIVE|PENDING|SUSPENDED|DELETED}`; 200

### Wallets
- POST `/api/super-admin/users/{user_id}/wallet-adjustments` — body `{amount, description?}`; 200
- GET `/api/super-admin/users/{user_id}/wallet` — 200

### Floors
- POST `/api/super-admin/floors` — body `{floor_code}`; 201 `{floor_id, floor_code}`
- PUT `/api/super-admin/floors/{floor_id}` — body `{floor_status}`; 200. Currently proxied through `api/admin/master/floors/{floor_id}` as a fallback for the ORDS-25001 CLOB audit bind (27 Nov 2026); `floor_code` is not accepted on this route until the fallback is reverted after redeploy.
- DELETE `/api/super-admin/floors/{floor_id}` — safe deactivation; 409 if active bookings

### Slots
- POST `/api/super-admin/floors/{floor_id}/slots` — body `{slot_number, vehicle_type_id}`; 201
- PUT `/api/super-admin/slots/{slot_id}` — body `{slot_number?, control_status?}`; 409 if active booking for maintenance/reserved
- DELETE `/api/super-admin/slots/{slot_id}` — deactivate; 409 if active booking

### Bookings
- POST `/api/super-admin/bookings/{booking_reference}/cancel` — refund + revenue reversal; 409 if entered/not cancellable

### (Live DB table viewer removed — all data now served by ORDS.)
- `users` view excludes password_hash
- 403 if table not whitelisted

### Analytics
Backed by VALID PL/SQL procedures (wired 2026-11-19): `qspark_r_overview`, `qspark_r_overtime`, `qspark_r_heatmap`, `qspark_r_revenue`. Response shapes are unchanged.
- GET `/api/super-admin/analytics/overview` → `{total_customers, total_bookings, completed_bookings, net_revenue, total_slots, occupied_slots, occupancy_percent}`
- GET `/api/super-admin/analytics/overtime` → `{overtime:[{day, count, amount}]}`
- GET `/api/super-admin/analytics/floor-heatmap` → `{floors:[{floor_code, floor_status, total_slots, occupied_slots, occupancy_percent}]}`
- GET `/api/super-admin/analytics/revenue?date_from&date_to` → `{by_floor, by_vehicle_type, by_day}`

### Reports (CSV)
- GET `/api/super-admin/reports/occupancy.csv`
- GET `/api/super-admin/reports/revenue.csv`
- 200 text/csv

---

## System control

### GET /api/system/status
- Roles: public
- 200: `{system_status: "ONLINE"|"OFFLINE"}`

### PATCH /api/system/super-admin/system/status
- Roles: SUPER_ADMIN only
- Body: `{system_status: ONLINE|OFFLINE, confirm_word: ONLINE|OFFLINE, password: <current password>}`
- Only `system_status` is forwarded to ORDS. `confirm_word` and `password` are consumed by the server gate and never sent to the backend.
- 200: `{system_status}`; 400 invalid; 403 `{error: "Confirmation failed", code: 403}` when the word or fresh password check fails
- Always proxied to ORDS, including when `WRITE_BACKEND=OIC`.

When OFFLINE: customers cannot hold/confirm bookings (503); QR entry/exit, wallet adjustments, walk-in registration, floor/slot control and all Super Admin controls remain available (confirmed 27 Nov 2026).

### GET /api/system/super-admin/write-backend
- Roles: SUPER_ADMIN only
- 200: `{write_backend: "ORDS"|"OIC", env_override: true|false, stored_write_backend: "ORDS"|"OIC"|null}`
- `env_override: true` means the environment variable wins and the UI locks the control. Invalid or missing stored values fail closed to `ORDS`.
- ORDS accepts either a Super Admin actor or the Flask service `X-QSPARK-Internal-Token` header on this GET; the header is bound with `ORDS.DEFINE_PARAMETER`. The browser route itself still enforces `SUPER_ADMIN`. The token is never sent in the URL query string.

### PATCH /api/system/super-admin/write-backend
- Roles: SUPER_ADMIN only
- Body: `{write_backend: ORDS|OIC, confirm_word: ORDS|OIC, password: <current password>}`
- 200: `{write_backend}`; 400 invalid value; 403 `{error: "Confirmation failed", code: 403}` when the word or fresh password check fails
- Always proxied to ORDS so a broken OIC cannot lock the Super Admin out. A `WRITE_BACKEND_CHANGE` audit row is appended only when the stored value changes.

### GET /api/system/super-admin/audit-log
- Roles: SUPER_ADMIN only
- 200: `{items: [{created_at, action_type, old_values, new_values, actor}]}` — latest 20 system-control audit rows (`SYSTEM_ONLINE`, `SYSTEM_OFFLINE`, `WRITE_BACKEND_CHANGE`, `SESSION_TIMEOUT_CHANGE`, `PAGE_ACCESS_CHANGE`), newest first. `actor` is the username joined from `created_by`; null values render as JSON null.
- 503 when `oracle/12_audit_log.sql` has not been deployed (ORDS 404). 403 for any other role, enforced by Flask and re-checked in Oracle against `users.role` (the `?actor_role=` query value is never trusted).
- Read only; always proxied to ORDS, never sent to OIC.

### GET /api/system/page-access
- Roles: SUPER_ADMIN only
- 200: `{items: [{page_key, role, enabled: "ON"|"OFF", updated_at, updated_by}]}` — stored rows only; a missing pair means ON.
- 503: `{code: 503, deployed: false, error: "<hint>"}` when `oracle/08e_ords_page_access.sql` has not been run (ORDS 404).
- 403 for any other role (checked by Flask and re-checked in Oracle against `users.role`).

### PATCH /api/system/page-access
- Roles: SUPER_ADMIN only
- Body: `{changes: [{page_key, role, enabled: "ON"|"OFF"}]}` — whole batch applied in one transaction.
- 200: `{updated: <count>}`
- 400: empty `changes`, role other than CUSTOMER/ADMIN, unknown page key for that role, invalid `enabled`, or a role left with zero enabled pages.
- Each changed pair writes a `PAGE_ACCESS_CHANGE` row to `audit_logs`. The Flask cache is invalidated on success.

### Page visibility (server-enforced)

`src/core/rbac.py` gates page routes, not APIs. `page(..., key=...)` in `app.py` returns `error.html` 403 when the role's page is disabled, and `base.html` hides the matching sidebar link. APIs keep their `require_role` / `require_admin` guards because endpoints are shared across pages (`/api/bookings/my`, `/api/slots/*`, `/api/wallet/transactions/me`).

The matrix is read on every page render, so the ORDS `GET` handler accepts any authenticated user (it only reveals which pages are disabled, which the reader already sees in their own nav). The Flask `/api/system/page-access` route stays Super Admin only, and the ORDS `PATCH` re-checks the caller's role against `users.role`. A body-level `code` in an HTTP 200 ORDS response counts as a failure, not a success.

- 17 real switches: CUSTOMER × 5 parking pages, ADMIN × 12 (5 parking + 7 operations). `SUPER_ADMIN` is locked on.
- `/confirm/<ref>` is not gated: it is reached from a live hold and blocking it would strand wallet funds.
- Post-login and `/` redirect to the first enabled page (`booking` first, so default behaviour is unchanged).
- If ORDS is unreachable the matrix fails open (every page allowed) and logs a warning.

---

## HTML page routes (Jinja2 shells)

Every page route below requires a signed-in session. Unknown roles receive `error.html` with HTTP 403. Page routes render markup only; data is fetched from the JSON APIs above by `src/static/js`.

| Route | Template | Roles |
|---|---|---|
| `/landing` | `landing.html` | public |
| `/login` | `login.html` | public |
| `/dashboard` | `dashboard.html` | any authenticated |
| `/booking` | `booking.html` | any authenticated |
| `/bookings/my` | `my_bookings.html` | any authenticated |
| `/wallet` | `wallet.html` | any authenticated |
| `/profile` | `profile.html` | any authenticated |
| `/confirm/<booking_reference>` | `confirm.html` | booking owner view; Admin+ allowed by API |
| `/admin/dashboard` | `admin_dashboard.html` | ADMIN, SUPER_ADMIN |
| `/admin/bookings` (alias `/admin/bookings/page`) | `admin_bookings.html` | ADMIN, SUPER_ADMIN |
| `/admin/customers` | `admin_customers.html` | ADMIN, SUPER_ADMIN |
| `/admin/slots` | `admin_slots.html` | ADMIN, SUPER_ADMIN |
| `/admin/analytics` | `admin_analytics.html` | ADMIN, SUPER_ADMIN |
| `/admin/master` | `admin_master.html` | ADMIN, SUPER_ADMIN |
| `/admin/qr-scan` | `qr_scan.html` | ADMIN, SUPER_ADMIN |
| `/super-admin/dashboard` | `super_admin_dashboard.html` | SUPER_ADMIN |
| `/super-admin/admins` | `super_admin_admins.html` | SUPER_ADMIN |
| `/super-admin/infrastructure` | `super_admin_infrastructure.html` | SUPER_ADMIN |
| `/super-admin/analytics` | `super_admin_analytics.html` | SUPER_ADMIN |
| `/super-admin/system` | `super_admin_system.html` | SUPER_ADMIN |

`GET /health` and `GET /` (redirect to `/landing` when signed out, or to the first enabled RBAC landing path when signed in) are also public. With the current landing order that server fallback is `/booking` when Booking is enabled; the login form's AJAX handler separately sends CUSTOMER to `/dashboard`, ADMIN to `/admin/dashboard` and SUPER_ADMIN to `/super-admin/dashboard`. HTML 404/500/400 render `error.html`; API paths receive JSON errors.

**Requested post-login change (not yet implemented):** every role should land on `/dashboard`, whose heading already renders `Welcome back, <name>`. Design: `docs/superpowers/specs/2026-11-30-post-login-dashboard-design.md`. Do not treat this paragraph as the current contract until the code and tests are updated.

## HTTP status codes used
- 200 OK, 201 Created, 400 Bad Request (validation or CSRF), 401 Unauthenticated, 402 Payment Required,
- 403 Forbidden, 404 Not Found, 409 Conflict, 413 Payload Too Large, 500 Server Error, 503 Service Unavailable
# QSPARK OIC integration map — CTO split + booking microservice (authoritative)

Status: project + all 3 connections created; all 8 integrations activated and verified (INT01–INT08), 33 operations total. OIC build is complete. Flask cutover implemented 2026-11-26: writes follow the stored/env `WRITE_BACKEND`, with ORDS retained for reads and recovery controls. CEH stays on INT01 only by user decision; INT02–INT08 wiring remains deferred. Remaining: INT01 blank `user` CEH mapping. IAM OAuth acceptance for the REST triggers was verified 2026-11-26; Q9 `instance_id` resolved.
Updated: 2026-11-26
Research: `VERSION 3.0/OIC details/` (index: `00-README.md`)

## Confirmed decisions

- **GET operations: ORDS only**, with **one** exception — `QSPARK_SLOTS_READ_V1`, a child integration of the booking microservice that calls ORDS through a REST Invoke connection. All 34 handlers in `oracle/08b_ords_reads.sql` stay live.
- **POST / PUT / PATCH / DELETE:** follows the runtime `WRITE_BACKEND` selector. Login/re-auth, page access, system status and the selector itself stay on ORDS for recovery; Flask uses OIC pass-through writes `INT03`–`INT08` for other writes.
- **One OIC project** holds every connection and integration, including the database connection.
- **CEO microservice directive (20 Nov 2026):** one functional flow — booking — is built as a true microservice: a parent orchestration with connected child integrations, each with its own error scope. Every other domain stays an individual pass-through integration.
- **Runtime switch (user requirement 20 Nov, implemented 26 Nov 2026):** `WRITE_BACKEND=ORDS|OIC`, default `ORDS`, stored in `qspark_system_settings` and managed by `oracle/11_write_backend_setting.sql`. An environment variable of the same name hard-overrides it and locks the UI. Flip without code edits or redeploy; both paths keep the same JSON/status contract.

Cancelled: the 7-integration / GET-dispatcher / 63-wrapper design and the Phase A/B OIC-fronts-ORDS design.

## Booking microservice — the one orchestrated flow

```text
INT01 QSPARK_BOOKING_FLOW_V1  (parent, 1 REST trigger)
   ├─ scope get  → INT02 QSPARK_SLOTS_READ_V1     → QSPARK ORDS (REST Invoke) → GET api/slots/availability
   └─ scope book → INT03 QSPARK_BOOKING_WRITES_V1 → QSPARK Database → sp_booking_hold + sp_booking_confirm
```

Each child has its own fault handler. An error in either child (`get` or `book`) bubbles to the parent's global scope, which stops the flow and returns `{code, step, error}` (`step` = `get` | `book`). Downstream audit/table handling is not ours. No notify scope, no email logic.

## Backend switch design (implemented)

- GET always uses ORDS directly, except the one slot-availability child above.
- Flask routes still call 4 write functions in `src/services/ords.py`: `ords_post`, `ords_put`, `ords_patch`, `ords_delete`. A request-scoped resolver reads `WRITE_BACKEND` from a DB row (validated, fails closed to `ORDS`) unless the environment variable overrides it.
- Only mapped writes go to `src/services/oic.py`: 31 pass-through operations on `INT03`–`INT08`. `INT01` is not called from Flask because it holds and confirms in one flow; `INT02` stays the internal read child.
- Login/re-auth, page access, system status and the write-backend toggle stay on ORDS even in `OIC` mode. Sensitive status/backend PATCHes require exact-word + fresh password confirmation.
- OIC uses OAuth `client_credentials` with a cached token and one 401 retry; headers carry `Authorization`, `X-QSPARK-Actor-Id` and `X-QSPARK-Internal-Token` as required, never `actor_role`. IAM acceptance of OAuth under the consumer scope is the remaining external check.
- `.env.example` documents only empty variable names; `.env` is never overwritten. About 40 call sites keep their current function names.
- **Never delete `oracle/08c_ords_writes.sql` handlers.** The ORDS write path stays runnable so rollback is a Super Admin action or one env change.
- Parity is covered by `tests/test_write_backend_switch.py` and `tests/test_oic_client.py` against a fake transport; no live OIC call was made by Flask in these tests.

## Live OIC inventory (reported by user, 2026-11-20)

| Object | Actual name | Type / role | Status |
|---|---|---|---|
| Project | `QSPARK Management System` | OIC project | **Created** |
| DB connection | `Qspark Database` | Oracle ATP — **Trigger and Invoke** (wallet + password) | **Created inside project, connection tested** |
| REST trigger connection | `QSPARK WRITE TRIGGER` | REST Trigger | **Created inside project** |
| REST invoke connection | `QSPARK ORDS` | REST Invoke | **Created inside project, test passed** |
| Integrations | — | — | **8 activated + verified (INT01–INT08); OIC build complete** |

The DB connection's "Trigger" role is unused; drag it into the Invoke lane only. Standalone `QSPARK GET TRIGGER` was unused by Flask and by the eight integrations. User confirmed the retirement on 26 Nov 2026; a live UI recheck found no connection under that name.

## Connections — final count: 3

| Name | Role used | Adapter | Purpose |
|---|---|---|---|
| `Qspark Database` | Invoke | Oracle ATP (wallet + password) | All 31 write stored-procedure calls |
| `QSPARK WRITE TRIGGER` | Trigger | REST | Trigger on all 8 integrations |
| `QSPARK ORDS` | Invoke | REST | Slot-availability child calls ORDS GET |

No fourth connection is in scope. No email/SMTP or notification connection exists. `QSPARK ORDS` Base URI: `https://ga97be9115f23e9-moviestreamworkshop.adb.ap-mumbai-1.oraclecloudapps.com/ords/nov_2026_batch/qsparking/api/v3/` (REST Invoke, Basic Authentication, username `NOV_2026_BATCH`; `moviestreamworkshop_high` is the wallet service name). The resource path is configured per operation, not on the connection.

## Common Error Handler (CEH) — external dependency (23 Nov 2026)

A shared CEH integration now exists outside `QSPARK Management System`, in project `INTEGRATION_CEH`: `COMMON_ERROR_HANDLER` (published V1.0.1; V1.0.0 had no `instance_id`). QSPARK fault handlers must call it — this supersedes the earlier "wire the external error handler later" note.

- Endpoint: `POST https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/INTEGRATION_CEH/COMMON_ERROR_HANDLER/1.0/ceh/{app-name}`
- `{app-name}` is short and case-sensitive. QSPARK value: `QSPARK` — confirmed 24 Nov 2026 by direct probe (row 87) and INT01 fault (row 88). Map it as a literal; mapping it from the fault errorCode logs under `406` instead.
- Request V1.0.1: `{"errorCode":"ERR-1001","errorMessage":"...","user":"...","instance_id":"XYZ12345"}`. `instance_id` is mandatory from V1.0.1.
- Response: `{"status":"SUCCESS","message":"Error logged"}`.
- Logs: `select * from common_error_log;` (each row has an `Error_ID`).
- QSPARK still replies `{code,step,error}` to its own caller. The CEH call lives in fault handlers only and never changes a success response. No email/notify step is added inside QSPARK — CEH owns the downstream email.

Wiring status: INT01 `get`, `book` and global handlers have a Map + Invoke with literal App Name `QSPARK`, validated on a real fault. CEH is intentionally limited to INT01 for now (user decision 2026-11-25); INT02–INT08 are unwired and will only be wired if explicitly requested. `instance_id` maps from `Integration Metadata → Runtime Details → Instance ID` (verified in log rows 130/131); `user` is blank in those rows and still needs correction. INT01 uses the existing `QSPARK ORDS`/`Qspark Database` invokes; no extra CEH connection was added.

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

### INT07 — activated and verified (2026-11-23)

Integration `QSPARK_ADMIN_USERS_V1` (project `QSPARK_MANAGEMENT_SYSTEM`, version `1.0`) is activated. Activated endpoint base:
```
https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_ADMIN_USERS_V1/1.0
```
Operations: `POST /admin/users`, `PUT /admin/users/{user_id}`, `DELETE /admin/users/{user_id}`, `POST /admin/users/{user_id}/wallet-adjustments`. OIC trigger uses Basic auth (`basicAuthentication`); every operation also requires header `X-QSPARK-Actor-Id` with a real active `QSPARK_USERS.user_id` (actor `1`, `pawan.simha`/`SUPER_ADMIN`, used in tests). Responses are always `{"data":"<JSON string>"}`.

Verified through Postman against Oracle `NOV_2026_BATCH`:
- create → `{"data":"{\"user_id\":54,\"username\":\"testuser1\",\"message\":\"Customer created\"}"}`; row 54 created with `CUSTOMER`/`PENDING`/wallet 1000.
- update → user 54 status/name changed; `UPDATE_USER` audit rows present.
- wallet adjust → `ADMIN_ADJUSTMENT`/`CREDIT` 2000, balance 1000 → 3000; unique ledger reference `TXN-20261123-043911404888-60EB2CDA`.
- delete → `{"data":"{\"message\":\"User deleted\"}"}`; soft delete, row retained with `account_status='DELETED'`, `updated_by=1`; `DELETE_USER` audit row `CUSTOMER → DELETED`.

Build lessons: each REST response must have a configured response payload (`{"data":"sample"}`) or the mapper target has no `data` field; a hand-pasted XSLT can leave a stale extra target element that fails validation with "Mapping is not associated with a valid target schema." Generate the mapping in Designer, then delete any stale manual node before Validate.

### INT06 — activated and verified (2026-11-23)

Integration `QSPARK_AUTH_V1` (project `QSPARK_MANAGEMENT_SYSTEM`, version `1.0`) is activated. Activated endpoint base:
```
https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_AUTH_V1/1.0
```
Operations: `POST /auth/login` (`login` → `sp_login`) and `PATCH /auth/me` (`profile_update` → `sp_profile_update`). Both require headers `X-QSPARK-Actor-Id` (real active `user_id`) and `X-QSPARK-Internal-Token`; `login` needs the token but no actor, `profile_update` needs both. OIC trigger auth: `basicAuthentication`. Responses are `{"data":"<JSON string>"}`; `password_hash` is never returned.

Verified in the OIC Test console with actor `1`:
- login → `{"data":"{\"user_id\":1,\"admin_id\":\"QSSA01\",...,\"role\":\"SUPER_ADMIN\",\"wallet_balance\":20205,\"account_status\":\"ACTIVE\"}"}` — full user, no `password_hash`.
- profile update → full user object with unchanged values (no-op body). A missing/bad token produced the wrapper's business error `{"data":"{\"code\":403,\"error\":\"Forbidden\"}"}`.

Build lessons: (1) `Map login` was empty (`<nstrgmpr:executeResponse/>`) — the Invoke's `P_JSON` OUT parameter was not exposed, so the trigger response had no source to map; fix is to enable `P_JSON` on the Invoke output, then map `P_JSON → Data` in Designer. (2) `PATCH /auth/me` returned 404 `Resource[/auth/me] not found` because the trigger operation's resource path was saved with a trailing space (`/auth/me `) — confirmed from the activated OpenAPI (`"/auth/me " : { "patch" : ... }`). Remove the trailing space, re-activate and re-test. (3) The earlier `Map profile_update` "Mapping is not associated with a valid target schema" was the same stale `nstrgmpr:` block seen in INT07; keep the generated `ns23:response-wrapper/ns23:data` mapping from `P_JSON`.

### INT01 — activated and verified (2026-11-24)

Integration `QSPARK_BOOKING_FLOW_V1` (project `QSPARK_MANAGEMENT_SYSTEM`, version `1.0`) is activated. Activated endpoint (prefix is the integration name, unlike INT02's `SLOTS_AVAILABLE`):

```
POST https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_BOOKING_FLOW_V1/1.0/bookings/orchestrate
```

Flow: trigger `book_slot` → scope `get` (Map + Invoke `QSPARK_SLOTS_READ_V1`, Default Handler with `COMMON_ERROR_HANDLER` invoke + `book_slot` error-reply map) → scope `book` (Map + Invoke `booking_hold`, Map + Invoke `booking_confirm`, reply Map `book_slot`, Default Handler with `COMMON_ERROR_HANDLER` invoke + `book_slot` error-reply map) → global fault handler (Map + Invoke `COMMON_ERROR_HANDLER` → Re-throw fault). All three CEH maps use literal App Name `QSPARK`; fault params are `getFaultObject`, `bookFaultObject`, `GlobalFaultObject`. `instance_id` maps from `Integration Metadata → Runtime Details → Instance ID`; `user` currently logs blank. OIC trigger auth: `basicAuthentication`; header `X-QSPARK-Actor-Id: 1`. Request body: `slot_id`, `user_id`, `actor_id`, `vehicle_number`, `vehicle_format`, `booked_from`, `booked_until`.

Verified in Postman on 2026-11-24: HTTP 200 with `{"message":"{\"booking_reference\":\"QSP-20261124-053810433007-61001DA3\",\"booking_status\":\"CONFIRMED\",\"amount_debited\":10,\"new_wallet_balance\":20195,\"qr_generated\":true,\"message\":\"Booking confirmed. QR generated.\"}"}`. The confirm `ref` is extracted from the hold response's `{"data":"..."}` string with `substring-before(substring-after(...,'&quot;booking_reference&quot;:&quot;'),'&quot;,')` — the mapper rejects `tokenize()[4]`. The reply Map sits **inside** the `book` scope so it can see the confirm response; an outer map only sees the trigger request.

Re-verified after adding all fault handlers and reactivating on 2026-11-24: HTTP 200 `{"message":"{\"booking_reference\":\"QSP-20261124-064530329834-61010E6F\",\"booking_status\":\"CONFIRMED\",\"amount_debited\":10,\"new_wallet_balance\":20195,\"qr_generated\":true,\"message\":\"Booking confirmed. QR generated.\"}"}` using a fresh vehicle `MH 12 Y 8888`, slot 16.

Debug finding: reusing a vehicle with an active booking makes hold return `{"data":"{\"code\":409,\"error\":\"Vehicle already has an active booking\"}"}`. The confirm map then extracts an empty `ref`, the confirm Invoke faults before calling the child, the `book` fault handler runs and the reply body is **blank with HTTP 200**. This is business-error-driven, not a broken map — both the hold request map and confirm map XSLT were inspected and are correct. Always use a fresh vehicle number per orchestration test.

Verified 24 Nov 2026: CEH invoke logs on a real fault — `common_error_log` row 88 `QSPARK | 406 | CASDK-0041...` after forcing literal app-name in all three CEH maps. The `book` fault handler also has map `book_slot` returning `{code, step, message}`; reused-vehicle fault now returns `{"code":406,"step":"book","message":"<![CDATA[CASDK-0041...]]>"}` instead of blank 200. Target has no `Error` field, so `message` carries the fault reason. The `get` scope has the same `book_slot` error-reply map (step `get`), activated 24 Nov 2026; no live get-fault trigger was available to test it.

### INT02 — activated and verified (2026-11-23)

Integration `QSPARK_SLOTS_READ_V1` (project `QSPARK_MANAGEMENT_SYSTEM`, version `1.0`) is activated. The activated resource prefix is **`SLOTS_AVAILABLE`**, not the integration name. Endpoint:
```
GET https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/SLOTS_AVAILABLE/1.0/slots/availability?floor_id=1&vehicle_type_id=2
```
OIC trigger auth: `basicAuthentication`; header `X-QSPARK-Actor-Id: 1`. Query params `floor_id`, `vehicle_type_id`. Flow: Trigger `slots_available` → Map `get_available_slots` → Invoke `QSPARK ORDS` `GET api/slots/availability` → Map `slots_available` → Reply. Unlike INT06/INT07, this child returns the **flat wrapper** `{"items":[...],"floor_id":..,"vehicle_type_id":..,"total":..}` directly — not `{"data":"..."}`.

Verified in the OIC Test console and Postman: `floor_id=1&vehicle_type_id=2` → `total:24`, 24 items (all `vehicle_type_id:2`, fields `slot_id`, `slot_number`, `floor_id`, `vehicle_type_id`, `control_status`, `status`, `floor_code`, `floor_status`, `vehicle_type`, `hourly_rate`, `overstay_rate`, `color`).

Build lessons: (1) a hand-pasted request mapper referenced undeclared `ns23` and failed with `subLanguageExecutionFault` — recreating the Map in Designer regenerated valid `ns24` and fixed it. (2) The original reply Map sourced `slots_available Request` (trigger query params) and echoed `{"floor_id":1,"vehicle_type_id":2}`; it must source `get_available_slots Response (REST)`. (3) Both the Invoke response sample and the Trigger response sample must contain one full item object — `"items":[]` produces no child fields in the mapper, so `items` maps to an empty array. (4) The response mapping is field-by-field from `Response Wrapper/items` into `Response Wrapper/Items`, plus `floor_id`, `vehicle_type_id`, `total`.

Backend fix deployed with INT02: the ORDS `api/slots/availability` handler now returns the documented wrapper, honours `vehicle_type_id`, and adds `floor_status` and `color`. Source in `oracle/08b_ords_reads.sql` updated to match.

### INT03 — activated and verified (2026-11-23)

Integration `QSPARK_BOOKING_WRITES_V1` (project `QSPARK_MANAGEMENT_SYSTEM`, version `1.0`) is built, activated and verified. Activated endpoint base:
```
https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_BOOKING_WRITES_V1/1.0
```
OIC trigger auth: `basicAuthentication`; every operation requires `X-QSPARK-Actor-Id: <active user_id>` (tests used `1`). Operations: `POST /bookings/hold` → `sp_booking_hold`; `POST /bookings/{ref}/confirm` → `sp_booking_confirm`; `POST /bookings/{ref}/cancel` → `sp_booking_cancel`; `POST /qr/scan` → `sp_booking_qr_scan`; `POST /admin/qr/scan` → `sp_admin_qr_scan`. Each branch is `Pick → Map → Invoke Qspark Database → Map`; request mappers build the procedure arguments as `p_dummy=0`, `p_actor_id` from the header, `p_path` from path params, `p_payload` from the JSON body, `p_token` blank, OUT `P_JSON → data`.

**Request shape matters:** `/bookings/hold`, `/qr/scan` and `/admin/qr/scan` take a JSON body and require `Content-Type: application/json`. `/bookings/{ref}/confirm` and `/bookings/{ref}/cancel` have **no request payload** — send **no body and no `Content-Type`**; sending either yields 415/400. All responses are HTTP 200 with `{"data":"<JSON string>"}`.

Verified in Postman against Oracle `NOV_2026_BATCH` on 2026-11-23:
- hold → `HELD` with a real `booking_reference`; duplicate slot window/vehicle correctly returned business 409s inside `data`.
- confirm → `CONFIRMED`, `amount_debited:10`, `new_wallet_balance:20195`, `qr_generated:true`.
- `qr/scan` twice → `ENTRY` then `EXIT`, with `overstay_hours:0`.
- `admin/qr/scan` on an already-exited booking → business 409 `Vehicle already exited`; a fresh confirmed booking is required for a successful MANUAL ENTRY.
- cancel → `CANCELLED`, `refund_amount:0`, `penalty_amount:0`, `new_wallet_balance:20205`.

Build lessons: (1) the template-parameter element is lowercase `ref` — XPath using `local-name()='Ref'` sends `{"ref":""}` and the wrapper returns 404 `Booking not found`; use `local-name()='ref' or local-name()='Ref'`. (2) A response Map can be `Map (Unconfigured)` even after Save/Activate; it must map `OutputParameters/P_JSON → Response Wrapper/Data` or OIC returns HTTP 200 with an empty body. (3) The ATP invoke warning about "4 minutes / fire-and-forget" does not apply — these procedures are synchronous. (4) A nillable response wrapper may need `xsi:nil="false"` rather than an empty `xsi:nil=""`.

### INT08 — activated and verified (2026-11-25)

Integration `QSPARK_SUPER_ADMIN_ADMINS_V1` (project `QSPARK_MANAGEMENT_SYSTEM`, version `1.0`) is activated. Activated endpoint base:

```
https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_SUPER_ADMIN_ADMINS_V1/1.0
```

Operations: `POST /super-admin/admins` → `sp_super_admin_create`; `PUT /super-admin/admins/{user_id}` → `sp_super_admin_update`; `PATCH /super-admin/admins/{user_id}/status` → `sp_super_admin_status`; `DELETE /super-admin/admins/{user_id}` → `sp_super_admin_delete`. OIC trigger auth: `basicAuthentication`. Every operation requires header `X-QSPARK-Actor-Id: <active user_id>`; tests used `1`. All responses are HTTP 200 `{"data":"<JSON string>"}`. Request mappers use `p_dummy=0`, actor from the header, `p_path` as JSON with lowercase `user_id`, `p_payload` from the request body, `p_token` blank; response mappers map `OutputParameters/P_JSON → data`.

Verified in Postman with OIC Basic auth and `X-QSPARK-Actor-Id: 1`:
- create → `{"data":"{\"user_id\":56,\"admin_id\":\"ADM261125035837826\",\"message\":\"Admin created\"}"}`.
- update on `56` → `{"data":"{\"message\":\"Admin updated\"}"}`.
- status with `{"account_status":"SUSPENDED"}` was reported working after fixing the map; the exact success response was not pasted into the chat.
- delete on an `ADMIN` row → `{"data":"{\"message\":\"Admin deleted\"}"}`; soft delete, row retained with `account_status='DELETED'`.
- `SUPER_ADMIN` rows are rejected by update/status/delete with business 403 messages. `DELETE /super-admin/admins/4` on an `ADMIN` row succeeded; `user_id=7` was a `SUPER_ADMIN` and returned `{"data":"{\"code\":403,\"error\":\"Only ADMIN accounts can be deleted\"}"}`. `account_status` accepts `ACTIVE|PENDING|SUSPENDED|DELETED`; `BLOCKED` is not valid.

Build lessons: (1) `X-QSPARK-Actor-Id` must be declared as a Custom Request Header on **each** operation; an unlisted header is dropped by OIC and the wrapper returns 401 `Authentication required`. (2) Editing the trigger reset `Map to sp_super_admin_create` to `Map (Unconfigured)` and left only `P_ACTOR_ID`, which caused 400 `full_name, phone, username and password_hash are required`; reconfigure the input map with `P_DUMMY`, `P_ACTOR_ID`, `P_PATH`, `P_PAYLOAD`, then Validate/Save/Activate. (3) Request-body fields must be matched with `local-name()` including capitalised alternatives (`Full Name`, `Account Status`) or the target fields arrive empty. (4) A NULL `account_status` passes the wrapper's `NOT IN` check because SQL three-valued logic returns NULL, then fails with `ORA-01407` on update; the map must supply `account_status`. (5) The four response maps must map `OutputParameters/P_JSON → data` or the body is blank.

### INT05 — activated and verified (2026-11-25)

Integration `QSPARK_ADMIN_CONFIG_V1` (project `QSPARK_MANAGEMENT_SYSTEM`, version `1.0`) is activated. Activated endpoint base:

```
https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_ADMIN_CONFIG_V1/1.0
```

Operations: `POST /admin/cancellation-rules` → `SP_RULE_CREATE`; `PUT /admin/cancellation-rules/{rule_id}` → `SP_RULE_UPDATE`; `DELETE /admin/cancellation-rules/{rule_id}` → `SP_RULE_DELETE`; `PUT /admin/master/slots/{slot_id}/status` → `SP_ADMIN_SLOT_STATUS`; `PATCH /admin/slots/{slot_id}/control-status` → `SP_ADMIN_SLOT_CONTROL`; `PUT /admin/master/floors/{floor_id}` → `SP_ADMIN_FLOOR_UPDATE`. OIC trigger auth: `basicAuthentication`; header `X-QSPARK-Actor-Id: 1`. Responses are HTTP 200 `{"data":"<JSON string>"}`.

Verified in OIC Test console and Postman: rule create (`rule_id:27`), rule update, rule delete (`Rule deactivated`), slot status (`ADMIN_RESERVED`), slot control restored to `ACTIVE`, floor update (`Floor updated`, floor 1 restored to `OPEN`). Reusing rule code `OICTEST001` correctly returned a business ORA-00001 inside `data`.

Build lessons: (1) template params must be `slot_id`/`floor_id`/`rule_id`, not generic `{id}`; (2) the custom header prefix (`ns24`, `ns22`, `ns26`, …) is per operation — Designer drag generates the right one, hand-pasting another operation's prefix validates but sends NULL; (3) the generated sample has two `X-QSPARK-Actor-Id` nodes, so the scalar path needs `[1]` or the map throws `XPath expression failed to execute`; (4) an empty Test Source panel gives the same XPath error — click **Generate inputs** first; (5) an Invoke with no procedure selected produces misleading faults.

### INT04 — activated and verified (2026-11-25)

Integration `QSPARK_SUPER_ADMIN_INFRA_V1` (project `QSPARK_MANAGEMENT_SYSTEM`, version `1.0`) is created/activated. Activated endpoint base:

```
https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_SUPER_ADMIN_INFRA_V1/1.0
```

All 10 trigger operations and all 10 invoke/response Map pairs are built, activated and verified in OIC Test console and Postman. OIC trigger auth: `basicAuthentication`; header `X-QSPARK-Actor-Id: 1`.

- `POST /super-admin/users/{user_id}/wallet-adjustments` — user 56 +10 then reversal −20, balance restored to 1000.
- `POST /super-admin/floors` — `floor_id:9` (OICF1), `floor_id:10` (OICF2).
- `PUT /super-admin/floors/{floor_id}` — `Floor updated`, floor 1 restored to `OPEN`.
- `DELETE /super-admin/floors/{floor_id}` — floor 10, `Floor deactivated`.
- `POST /super-admin/floors/{floor_id}/slots` — `{"slot_id":258,"slot_number":"OIC1"}`; repeat returned business 409 `Slot number already exists on this floor`.
- `PUT /super-admin/slots/{slot_id}` — slot 258 `MAINTENANCE` then restored to `ACTIVE`. First Postman call returned 405 because the trigger operation had been saved with the wrong verb; correcting it to `PUT` and re-activating fixed it.
- `DELETE /super-admin/slots/{slot_id}` — slot 258, `Slot deactivated`.
- `POST /super-admin/bookings/{ref}/cancel` — ref `QSP-20261124-053810433007-61001DA3` → `CANCELLED`, `refund_amount:10`; retry correctly returned 409 `Only HELD or CONFIRMED bookings can be cancelled`.
- `PATCH /system/super-admin/session` — `{"idle_timeout_minutes":15}`; the original setting was not recorded before the test and was recovered later as 20 from the audit log.
- `PATCH /system/super-admin/system/status` — `OFFLINE` then restored to `ONLINE`.

Build rule confirmed here: tick *Add and review parameters* only when the resource URI contains `{param}`; no-body operations omit *Configure a request payload*.

The full repeatable flow (naming, XSLT skeleton, verify template, gotchas) is in `VERSION 3.0/OIC details/11-verified-build-pattern.md`.

## Multiverb capacity

Max 11 operations per multiverb REST trigger. Pass-through load: `2 / 4 / 4 / 5 / 6 / 10` = 31 operations; `QSPARK_SUPER_ADMIN_INFRA_V1` has 1 spare slot. The parent has 1 trigger and the slots child has 1, so the 11-cap is not a constraint for them. Business identifiers required: `actor_id`, `booking_ref`, `operation`.

## Write wrappers — generated and compiled VALID

`oracle/10_oic_write_wrappers.sql` is generated by `tools/gen_oic_wrappers.py` from `oracle/08c_ords_writes.sql` (30 write handlers) plus the login handler in `oracle/08d_ords_auth.sql`. Package `QSPARK_OIC_WRITE` has 31 procedures; PACKAGE and PACKAGE BODY both compiled `VALID` in `NOV_2026_BATCH` on 2026-11-22. Signature: `p_dummy IN`, `p_actor_id IN`, `p_path IN CLOB`, `p_payload IN CLOB`, `p_token IN VARCHAR2`, `p_json OUT CLOB`. `sp_login` requires the internal token and no longer returns `password_hash`; `sp_profile_update` requires the internal token plus an active actor id and treats empty strings as "field not supplied". Regenerate from the generator; never hand-edit the SQL. Run scripts in SQL Developer only — never silently. Caution: the current generated file carries OIC-only fixes (token gate, `password_hash` removal, empty-string handling) that are **not** in `08c_ords_writes.sql` / `08d_ords_auth.sql`; reapply them after regenerating.

## Totals

| Item | Count |
|---|---:|
| OIC projects | 1 (created) |
| OIC connections in project | 3 of 3 created |
| OIC integrations | 8 of 8 activated + verified (INT01–INT08) |
| Multiverb write operations | 31 |
| Microservice child GET operations in OIC | 1 |
| Orchestration triggers | 1 |
| Total OIC operations | 33 |
| ORDS GET handlers kept | 34 |

## Status log

| Date | Event |
|---|---|
| 2026-11-19 | `QSPARK GET TRIGGER` REST connection created (standalone, empty). |
| 2026-11-26 | `QSPARK GET TRIGGER` retirement confirmed by user; live UI recheck found no connection under that name. |
| 2026-11-19 | CTO revised plan: GET→ORDS, writes→OIC, one project. |
| 2026-11-20 | Oracle docs researched; 6 write integrations mapped; GET dispatcher cancelled. |
| 2026-11-20 | Project `QSPARK Management System` created. |
| 2026-11-20 | `Qspark Database` ATP connection created inside project, Trigger+Invoke, test passed. |
| 2026-11-20 | `oracle/10_oic_write_wrappers.sql` compiled VALID (31 procedures). |
| 2026-11-20 | First `QSPARK_AUTH_V1` trigger attempt failed with `ICS-18122: Another artifact already exists with the name entered`; no node was created. Integration discarded; build fresh. |
| 2026-11-20 | CEO microservice directive: one booking orchestration with child integrations and per-scope error handling. Plan re-cut to 3 connections / 8 integrations / 33 operations. |
| 2026-11-20 | Booking flow trimmed to two scopes (`get`, `book`); no notify/email scope; child errors return to parent, downstream audit out of scope. |
| 2026-11-20 | All 3 connections created: `QSPARK WRITE TRIGGER` (REST Trigger), `QSPARK ORDS` (REST Invoke, Basic auth, username `NOV_2026_BATCH`, base `.../api/v3/`, test passed). |
| 2026-11-22 | `10_oic_write_wrappers.sql` re-run in SQL Developer; package + body `VALID` (32 procedures). Login no longer returns `password_hash`; profile update now checks internal token and active actor. |
| 2026-11-22 | `QSPARK_AUTH_V1` trigger built with both operations; response contract is `{"data":"<json string>"}` for both. Request mappers use `local-name()` XPaths. `$1 P_DUMMY/P_ACTOR_ID/P_PATH/P_PAYLOAD/P_TOKEN`, OUT `OutputParameters/P_JSON`. |
| 2026-11-22 | BLOCKER: `Map profile_update` fails Validate with "Mapping is not associated with a valid target schema." after the response sample was committed. Suspect old schema reference (`.../auth_REQUEST/profile_update/types`) vs regenerated (`.../auth/profile_update/types`). Integration not activated. |
| 2026-11-23 | INT07 `QSPARK_ADMIN_USERS_V1` built with 4 multiverb operations; request mappers use `local-name()` XPaths; response mappers output `data`. Activated. |
| 2026-11-23 | INT07 verified in Postman: OIC Basic auth + `X-QSPARK-Actor-Id: 1`; create/update/wallet/delete all wrote to Oracle; wallet ledger and audit rows confirmed. |
| 2026-11-23 | INT06 `QSPARK_AUTH_V1` built with `login` (POST `/auth/login`) and `profile_update` (PATCH `/auth/me`); empty `Map login` filled from `P_JSON`; stale `nstrgmpr:` block removed from `Map profile_update`; trailing space removed from the `/auth/me` resource path. Activated. |
| 2026-11-23 | INT06 verified in OIC Test console: login returns full user with no `password_hash`; profile update returns full user object; bad token returns business 403 inside `data`. |
| 2026-11-23 | ORDS `api/slots/availability` handler redeployed: documented wrapper, `vehicle_type_id` filter, `floor_status` and `color`; repo SQL synced. |
| 2026-11-23 | INT02 `QSPARK_SLOTS_READ_V1` built, activated and verified in OIC Test console and Postman (24 items for floor 1 / vehicle type 2). |
| 2026-11-23 | INT03 `QSPARK_BOOKING_WRITES_V1` built with 5 multiverb operations, activated and verified in Postman: hold, confirm, QR ENTRY/EXIT, admin QR rejection, cancel. Fixed lowercase `ref` in `p_path` for confirm/cancel and configured the confirm/cancel response maps (`P_JSON → data`). |
| 2026-11-25 | INT08 `QSPARK_SUPER_ADMIN_ADMINS_V1` activated and verified in Postman: create, update, status, delete. Added `X-QSPARK-Actor-Id` to all four trigger operations; rebuilt the create input map after the trigger edit cleared it; fixed the status `P_PAYLOAD` that caused ORA-01407. |
| 2026-11-25 | INT05 `QSPARK_ADMIN_CONFIG_V1` built, activated and verified: rule create/update/delete, slot status, slot control, floor update. Per-operation header prefixes and `[1]` on the actor header were required to avoid NULL actor and XPath faults. |
| 2026-11-25 | INT04 `QSPARK_SUPER_ADMIN_INFRA_V1` built, activated and verified in OIC Test and Postman: wallet adjust/reversal, floor create/update/delete, slot create/update/delete, super booking cancel, session timeout, system status. Documented the repeatable build pattern in `11-verified-build-pattern.md`. OIC phase complete (8 integrations, 33 operations). |

## Remaining work (2026-11-26 — OIC build complete, Flask cutover implemented)

**A. OIC integrations — all built, activated and verified.** CEH is scoped to INT01 only; no further wiring planned unless requested (item D below).

| # | Integration | Ops | Status |
|---:|---|---:|---|
| 1 | INT01 `QSPARK_BOOKING_FLOW_V1` | 1 trigger | Done: Active, all fault handlers wired, CEH row verified, book/get error-reply maps activated |
| 2 | INT08 `QSPARK_SUPER_ADMIN_ADMINS_V1` | 4 | Done: Active, create/update/status/delete verified in Postman |
| 3 | INT05 `QSPARK_ADMIN_CONFIG_V1` | 6 | Done: Active, all six operations verified in OIC Test and Postman |
| 4 | INT04 `QSPARK_SUPER_ADMIN_INFRA_V1` | 10 | Done: Active, all ten operations verified in OIC Test and Postman |

Booking atomicity decision: **keep `sp_booking_hold` and `sp_booking_confirm` separate** (30-minute hold); confirm re-validates and posts money atomically. No combined procedure, no saga.

**B. Flask cutover — implemented 2026-11-26.**
- `oracle/11_write_backend_setting.sql` deployed by the user; stored selector plus ORDS GET/PATCH handlers are live.
- `src/services/oic.py` maps 31 pass-through operations, unwraps `data`, sends OAuth bearer + actor/internal headers, retries once on 401.
- Request-scoped selector in `src/services/ords.py`; control-plane writes stay on ORDS; new Super Admin API and page controls require exact word + password.
- Focused tests: `test_write_backend_switch.py`, `test_oic_client.py`, `test_super_admin_guard.py`, `test_confirmation_gate.py`. Any new money flow must extend reconciliation tests before enabling it in OIC mode.
- Verified 26 Nov 2026: IAM accepts `client_credentials` with HTTP Basic client auth plus `scope` in the body; a direct OIC `PATCH .../auth/me` returned the expected envelope. A no-op profile write through Flask also returned `200` with `WRITE_BACKEND=OIC` and zero ORDS PATCH calls.
- The 26 Nov 2026 system-change audit viewer (`oracle/12_audit_log.sql`, `GET /api/system/super-admin/audit-log`) is ORDS-only and needs no OIC integration.

**C. Security.** Keep `QSPARK_INTERNAL_TOKEN` and OIC credentials in `.env` only. If any credential changes, update `.env`, `qspark_system_settings` and all Postman / OIC test headers together.

**D. CEH wiring (new org dependency).** `COMMON_ERROR_HANDLER` V1.0.1 is wired into all three INT01 handlers with literal App Name `QSPARK`; real-fault logging verified in `common_error_log` row 88. INT02–INT08 are intentionally not wired (user decision 2026-11-25) — do not add CEH handlers there unless explicitly requested. On 2026-11-25 the CEH owner registered the recipient for App Name `QSPARK`; a forced INT01 `book` fault produced log row 128 (`QSPARK | 406`) and an email to `pawan.simha@conneqtiongroup.com`, so CEH email delivery is confirmed. That row also resolved Q9: `user`/`instance_id` both mapped from `$tracking_var_3` and logged `1`, whereas real OIC instance ids look like `A05__ujKEfGnauXizVD_8w`. `instance_id` was switched to the `Integration Metadata → Runtime Details → Instance ID` source in all three INT01 CEH maps; forced faults produced rows 130/131 with real ids (`yUht7OjOEfGnauXizVD_8w`, `2Vyjx-jOEfGSG7t0hlSRHQ`) and email delivery. Both rows have blank `CREATED_BY`, so fix the `user` mapping in all three maps before wiring the seven remaining integrations. Use the same metadata source for `instance_id`.

**E. Docs / cleanup.** Endpoint URLs and verification results recorded for all 8 integrations. Standalone `QSPARK GET TRIGGER` was retired and confirmed absent in the live UI; no QSPARK code or integration uses it. The original `idle_timeout_minutes` was 20, recovered from the 2026-11-25 `SESSION_TIMEOUT_CHANGE` audit row; the current stored value is 15. Restoring 20 is a product decision, not an agent change. Flask page sessions no longer depend on this row: `SESSION_TIMEOUT=1800` (30 minutes) drives both idle and absolute expiry in `app.py`.

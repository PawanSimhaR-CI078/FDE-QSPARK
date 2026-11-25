# Build runbook — QSPARK V3 OIC writes

## You do in OIC

1. **Create project**
   - Projects → Add → Create → New project → Choose.
   - Name: `QSPARK Management System` (created 2026-11-20); identifier is uppercase.
   - Description: `QSPARK V3 write middleware (ORDS remains read path)`.

2. **Add connections — DONE (3 of 3)**
   - `Qspark Database`: Oracle ATP, Trigger + Invoke (use Invoke only), wallet uploaded, test passed.
   - `QSPARK WRITE TRIGGER`: REST, Role Trigger, no URL, no connection security. Leave standalone `QSPARK GET TRIGGER` untouched.
   - `QSPARK ORDS`: REST, Role Invoke, security **Basic Authentication**, username `NOV_2026_BATCH` (`moviestreamworkshop_high` is the wallet service name, not a user). Base URI: `https://ga97be9115f23e9-moviestreamworkshop.adb.ap-mumbai-1.oraclecloudapps.com/ords/nov_2026_batch/qsparking/api/v3/`. Access type: Public gateway. Test passed. Resource path goes on each operation, not the connection.
   - Auth headers `X-QSPARK-Internal-Token` / `X-QSPARK-Actor-Id`: mechanism still to be confirmed; do not hardcode a token yet.

3. **Create 8 application integrations** inside `QSPARK Management System` using names from `06-integration-map-revised.md`: 6 pass-through writes, then `QSPARK_SLOTS_READ_V1`, then `QSPARK_BOOKING_FLOW_V1`. Build each integration fresh — do not re-add operations to an existing one (`ICS-18122: Another artifact already exists with the name entered`).

4. **Configure each REST trigger**
   - Drag `QSPARK WRITE TRIGGER` to the trigger lane.
   - Enable multi-resource/verb mode (max 11).
   - Add the operation rows from the map.
   - Configure template parameters such as `{id}` / `{ref}` and query params in the wizard so they appear in the mapper.
   - Set business identifier tracking variables for every operation.

5. **Configure each invoke**
   - Drag `Qspark Database` to Invoke.
   - Basic Info → **Invoke a Stored Procedure**.
   - Select schema `NOV_2026_BATCH`, package `QSPARK_OIC_WRITE`, procedure from map.
   - IN params: `p_dummy`(0), `p_actor_id`(from `X-QSPARK-Actor-Id`), `p_path`(JSON of path params), `p_payload`(raw body), `p_token`(login only). OUT: `p_json` → REST response body verbatim.
   - Per-operation fields/paths: see the contract table in `06-integration-map-revised.md`.
   - **`oracle/10_oic_write_wrappers.sql` compiled VALID (2026-11-20)** — both PACKAGE and PACKAGE BODY. 31 procedures.

6. **Add fault handling**
   - Add global fault handling per integration.
   - Call the shared CEH (`COMMON_ERROR_HANDLER` V1.0.1) from every fault handler: `POST .../project/INTEGRATION_CEH/COMMON_ERROR_HANDLER/1.0/ceh/QSPARK` with `{"errorCode":"...","errorMessage":"...","user":"...","instance_id":"..."}`. `instance_id` is mandatory from V1.0.1.
   - Return `{"code":500,"error":"..."}` on unexpected errors; never leak stack traces or passwords. No email/notify step inside QSPARK — CEH handles that downstream.

7. **Activate**
   - Save, validate, activate.
   - Record the project endpoint URL for each integration in `06-integration-map-revised.md`.

## REST trigger wizard — exact field answers (OIC 26.10)

When the wizard shows **Configure Resource Configuration → REST trigger**, fill only these per operation; accept defaults for the rest:

- **Provide an operation name** → operation id from the contract table (e.g. `login`, `profile_update`, `booking_hold`).
- **What does this operation do?** → one short line, e.g. `Authenticate user and issue session` (optional description).
- **What is the endpoint's relative resource URI?** → resource path from the contract table (e.g. `/auth/login`, `/bookings/{ref}/confirm`). Declare `{...}` template params in the wizard.
- **What action do you want to perform on the endpoint?** → verb from the contract table (`post` / `put` / `patch` / `delete`). The only `get` in OIC is the microservice child `QSPARK_SLOTS_READ_V1`.
- **Select any options to configure** → tick *Add and review parameters* (for path/query params), *Configure a request payload* (if the operation has body fields), *Configure this endpoint to receive the response*.
- **Configure Request Headers → Custom** → add `X-QSPARK-Actor-Id` (and `X-QSPARK-Internal-Token` for login) as string headers.
- **CORS / Custom JWT Claims** → leave defaults unless told otherwise.

Repeat once per operation, then Continue. Per-integration operation values are in `06-integration-map-revised.md`.

## Build the booking microservice (after the 6 pass-through integrations)

1. **Child `QSPARK_SLOTS_READ_V1`**
   - Trigger: `QSPARK WRITE TRIGGER`, `GET /slots/availability` (query `floor_id`, `vehicle_type_id`).
   - Invoke: `QSPARK ORDS` → `GET api/slots/availability`; pass query params; map its JSON to a compact slot list.
   - Own fault handler: return `{"code":500,"step":"get","error":"..."}`; never leak stack traces.

2. **Reuse `QSPARK_BOOKING_WRITES_V1` as the book child**
   - Parent calls its `booking_hold` then `booking_confirm` operations.
   - Own fault handler. Open decision: one atomic PL/SQL procedure for hold+confirm, or saga compensation.

3. **Parent `QSPARK_BOOKING_FLOW_V1`**
   - App-Driven Orchestration, trigger `QSPARK WRITE TRIGGER`, `POST /bookings/orchestrate`.
   - Two scopes only: `get` → `QSPARK_SLOTS_READ_V1`; `book` → `QSPARK_BOOKING_WRITES_V1`. No `notify` scope.
   - Each scope has its own fault handler. An error in either child bubbles to the parent global scope, which stops the flow and returns `{code, step, error}`.
   - Downstream audit handling of that error is not ours. No email logic; the frontend shows its own confirmation message.

## I do in the repo (after you switch agents / give endpoint URLs)

1. Generate `oracle/10_oic_write_wrappers.sql` with the 31 wrapper procedures (`tools/gen_oic_wrappers.py`).
2. Add an OIC write client beside `src/services/ords.py`.
3. Add `WRITE_BACKEND=OIC|ORDS` config, default `ORDS` until parity passes.
4. Route only state-changing Flask API calls through OIC; leave all GETs on ORDS.
5. Add parity checks: status + JSON body comparison for each write case.
6. Update `documents/markdown/api.md`, `deployment.md`, `test-results.md` and the V3 docs.

## Exit criteria

- All 8 integrations active in `QSPARK Management System` (3 connections present).
- 31 wrapper procedures VALID in Oracle.
- GETs still served by ORDS with unchanged responses, except the one microservice slot child.
- Booking parent returns one response; any child error bubbles to it and it stops with `{code, step, error}`.
- Writes return identical JSON/status shapes through OIC.
- ORDS objects untouched; backup log still clean.

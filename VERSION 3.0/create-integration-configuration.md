# Create Integration — starting configuration template

Purpose: every field needed to create one OIC integration in `QSPARK Management System`, in the order the wizard asks for them. Copy a row-set per integration.

Status: working template, updated 2026-11-20.
Contract source: `VERSION 3.0/OIC details/06-integration-map-revised.md`.
API body/schema source: `documents/markdown/api.md`.

## Step 0 — pick the trigger

| Choice | When |
|---|---|
| `QSPARK WRITE TRIGGER` | **Every** integration below. REST, Trigger role. |
| `Qspark Database` | Never as a trigger. It is Invoke-only for stored procedures. |

`QSPARK ORDS` is Invoke-only, used by INT02 alone.

## Step 1 — integration-level fields

| # | Wizard field | Where to get it | INT01 value (worked example) |
|---|---|---|---|
| 1 | Integration style | Rule below | App-Driven Orchestration (Application) |
| 2 | Name | Inventory table below | `QSPARK_BOOKING_FLOW_V1` |
| 3 | Identifier | Auto-generated from name | `QSPARK_BOOKING_FLOW_V1` |
| 4 | Description | One line | `QSPARK booking orchestration: get slots then book; child errors return to parent` |
| 5 | Trigger connection | Step 0 | `QSPARK WRITE TRIGGER` |
| 6 | Trigger name | Operation name of first op | `book_slot` |
| 7 | Trigger description | One line | `Receives a booking request and orchestrates the flow` |
| 8 | Multi-resource / multi-verb? | Rule below | **No — single** |

**Style rule:** INT01 = App-Driven Orchestration. INT02–INT08 = Application (App-Driven). Never Scheduled, never Event.

**Multi-resource rule (new CEO limit):** **Yes only for INT04 and INT05** (the two multi-verb integrations). **No** for INT01, INT02, INT03, INT06, INT07, INT08.

## Step 2 — trigger endpoint fields (per operation)

| # | Wizard field | Rule | INT01 value |
|---|---|---|---|
| 9 | Operation name | Contract table; if the wizard forces `default`, leave it and confirm on the summary screen | `book_slot` |
| 10 | What does this operation do? | One line | `Orchestrate slot availability lookup then booking` |
| 11 | Endpoint relative resource URI | Contract table | `/bookings/orchestrate` |
| 12 | What action does the endpoint perform? | Contract table | `POST` |
| 13 | Request media type | Always | JSON |
| 14 | Response media type | Always | JSON |

## Step 3 — "Select any options to configure"

| Option | Tick? |
|---|---|
| Add and review parameters for this endpoint | **Leave unticked** (no path/query params on INT01; tick only when a `{id}`/`{ref}`/query param exists) |
| Configure a request payload for this endpoint | **Tick** |
| Configure this endpoint to receive the response | **Tick** |

## Step 4 — headers and other options

| Option | Choice | Note |
|---|---|---|
| Configure Request Headers | **Custom** | Add `X-QSPARK-Actor-Id` (string). Add `X-QSPARK-Internal-Token` for `login` only. |
| Configure Response Headers | **Standard** | No custom response headers. |
| Configure CORS | **Leave unticked** | |
| Configure Custom JWT Claims | **Leave unticked** | |

## Step 5 — inline JSON payloads

Request payload (configure request — paste as the sample):

```json
{
  "actor_id": 5,
  "slot_id": 12,
  "vehicle_number": "KA01AB1234",
  "vehicle_format": "std1",
  "booked_from": "2026-11-20T10:00:00",
  "booked_until": "2026-11-20T12:00:00",
  "user_id": 5
}
```

Response payload (configure response — paste as the sample):

```json
{
  "code": 200,
  "step": "book",
  "booking_reference": "QSP20261120ABC123",
  "booking_status": "CONFIRMED",
  "amount_debited": 40.0,
  "new_wallet_balance": 460.0,
  "message": "Booking confirmed"
}
```

Fault payload: `{"code": 500, "step": "book", "error": "..."}` (`step` = `get` or `book`).

For all other operations, copy the body from `documents/markdown/api.md`; never invent fields.

## Step 6 — invoke (all except INT01/INT02)

| Field | Value |
|---|---|
| Connection | `Qspark Database` |
| Type | Invoke a Stored Procedure |
| Schema | `NOV_2026_BATCH` |
| Package | `QSPARK_OIC_WRITE` |
| Procedure | From the contract table below |
| IN `p_dummy` | `0` |
| IN `p_actor_id` | `X-QSPARK-Actor-Id` |
| IN `p_path` | JSON of path params, e.g. `{"ref":"QSP..."}` |
| IN `p_payload` | Raw request body |
| IN `p_token` | Internal token (login only) |
| OUT `p_json` | Response body verbatim |

INT02 invoke: `QSPARK ORDS` → `GET api/slots/availability` with optional query params `floor_id`, `vehicle_type_id`. INT01 has no direct invoke; it calls INT02 and INT03 through scopes.

## Step 7 — scopes and fault handling (INT01 only)

- Create scopes `get` and `book`; each gets its own fault handler.
- Each fault handler calls the shared CEH at `POST .../project/INTEGRATION_CEH/COMMON_ERROR_HANDLER/1.0/ceh/QSPARK` with `{"errorCode":"...","errorMessage":"...","user":"...","instance_id":"..."}`, then returns `{code,step,message}` (the trigger response schema has no `Error` field; `step` is the literal `get` or `book`). Built and verified 24 Nov 2026.
- Same CEH call is still to be added to the global fault handler of INT02–INT08. For new builds, map `{app-name}` as the literal `QSPARK` — mapping it from the fault errorCode logs under `406` instead.
- No `notify` scope and no email logic inside QSPARK — CEH handles the email downstream.

## Integration inventory

| ID | Name | Style | Multi-resource? | Ops |
|---|---|---|---|---:|
| INT01 | `QSPARK_BOOKING_FLOW_V1` | Orchestration | No | 1 |
| INT02 | `QSPARK_SLOTS_READ_V1` | Application | No | 1 |
| INT03 | `QSPARK_BOOKING_WRITES_V1` | Application | No | 5 |
| INT04 | `QSPARK_SUPER_ADMIN_INFRA_V1` | Application | **Yes** | 10 |
| INT05 | `QSPARK_ADMIN_CONFIG_V1` | Application | **Yes** | 6 |
| INT06 | `QSPARK_AUTH_V1` | Application | No | 2 |
| INT07 | `QSPARK_ADMIN_USERS_V1` | Application | No | 4 |
| INT08 | `QSPARK_SUPER_ADMIN_ADMINS_V1` | Application | No | 4 |

Total: **8 integrations, 33 operations, 2 multi-verb**.

## Operation matrix (name / resource / verb / wrapper)

**INT02 — `QSPARK_SLOTS_READ_V1`** (invoke `QSPARK ORDS`)
| Operation | Resource | Verb | Query params | Invoke |
|---|---|---|---|---|
| `slots_available` | `/slots/availability` | GET | `floor_id`, `vehicle_type_id` (optional) | `QSPARK ORDS` → `GET api/slots/availability` |

**INT03 — `QSPARK_BOOKING_WRITES_V1`**
| Operation | Resource | Verb | Wrapper |
|---|---|---|---|
| `booking_hold` | `/bookings/hold` | POST | `sp_booking_hold` |
| `booking_confirm` | `/bookings/{ref}/confirm` | POST | `sp_booking_confirm` |
| `booking_cancel` | `/bookings/{ref}/cancel` | POST | `sp_booking_cancel` |
| `booking_qr_scan` | `/qr/scan` | POST | `sp_booking_qr_scan` |
| `admin_qr_scan` | `/admin/qr/scan` | POST | `sp_admin_qr_scan` |

**INT04 — `QSPARK_SUPER_ADMIN_INFRA_V1`** (multi-verb)
| Operation | Resource | Verb | Wrapper |
|---|---|---|---|
| `super_user_wallet_adjust` | `/super-admin/users/{id}/wallet-adjustments` | POST | `sp_super_user_wallet_adjust` |
| `floor_create` | `/super-admin/floors` | POST | `sp_floor_create` |
| `floor_update` | `/super-admin/floors/{id}` | PUT | `sp_floor_update` |
| `floor_delete` | `/super-admin/floors/{id}` | DELETE | `sp_floor_delete` |
| `slot_create` | `/super-admin/floors/{id}/slots` | POST | `sp_slot_create` |
| `slot_update` | `/super-admin/slots/{id}` | PUT | `sp_slot_update` |
| `slot_delete` | `/super-admin/slots/{id}` | DELETE | `sp_slot_delete` |
| `super_booking_cancel` | `/super-admin/bookings/{ref}/cancel` | POST | `sp_super_booking_cancel` |
| `session_timeout_update` | `/system/super-admin/session` | PATCH | `sp_session_timeout_update` |
| `system_status_update` | `/system/super-admin/system/status` | PATCH | `sp_system_status_update` |

**INT05 — `QSPARK_ADMIN_CONFIG_V1`** (multi-verb)
| Operation | Resource | Verb | Wrapper |
|---|---|---|---|
| `admin_slot_control` | `/admin/slots/{id}/control-status` | PATCH | `sp_admin_slot_control` |
| `admin_floor_update` | `/admin/master/floors/{id}` | PUT | `sp_admin_floor_update` |
| `admin_slot_status` | `/admin/master/slots/{id}/status` | PUT | `sp_admin_slot_status` |
| `rule_create` | `/admin/cancellation-rules` | POST | `sp_rule_create` |
| `rule_update` | `/admin/cancellation-rules/{id}` | PUT | `sp_rule_update` |
| `rule_delete` | `/admin/cancellation-rules/{id}` | DELETE | `sp_rule_delete` |

**INT06 — `QSPARK_AUTH_V1`**
| Operation | Resource | Verb | Wrapper | Extra header |
|---|---|---|---|---|
| `login` | `/auth/login` | POST | `sp_login` | `X-QSPARK-Internal-Token` |
| `profile_update` | `/auth/me` | PATCH | `sp_profile_update` | `X-QSPARK-Actor-Id`, `X-QSPARK-Internal-Token` |

Verified 2026-11-23: built, activated and tested in the OIC Test console. `login` must have `P_JSON` enabled on the `sp_login` Invoke output, then map `P_JSON → Data` — an empty `Map login` returns blank HTTP 200. `profile_update` needs the same `P_JSON → Data` response mapping; remove any stale `nstrgmpr:` wrapper block before Validate. The `/auth/me` resource path must have **no trailing space** — `/auth/me ` makes OIC return 404 `Resource[/auth/me] not found`. Gender values: `MALE|FEMALE|OTHER|PREFER_NOT_TO_SAY`.

**INT07 — `QSPARK_ADMIN_USERS_V1`**
| Operation | Resource | Verb | Wrapper |
|---|---|---|---|
| `admin_user_create` | `/admin/users` | POST | `sp_admin_user_create` |
| `admin_user_update` | `/admin/users/{id}` | PUT | `sp_admin_user_update` |
| `admin_user_delete` | `/admin/users/{id}` | DELETE | `sp_admin_user_delete` |
| `admin_user_wallet_adjust` | `/admin/users/{id}/wallet-adjustments` | POST | `sp_admin_user_wallet_adjust` |

Verified 2026-11-23: built, activated and tested end to end in Postman with OIC Basic auth + `X-QSPARK-Actor-Id: 1`. Build gotcha for the response mapper: the trigger operation must have **"Configure this endpoint to receive the response"** enabled with sample `{"data":"sample"}`, otherwise the target has no `data` field and validation fails with "Mapping is not associated with a valid target schema." Map `OutputParameters/P_JSON` → `data` in Designer; if XSLT was hand-edited, remove any stale extra `data` element before Validate. Response body format is `{"data":"<JSON string>"}`.

**INT08 — `QSPARK_SUPER_ADMIN_ADMINS_V1`**
| Operation | Resource | Verb | Wrapper |
|---|---|---|---|
| `super_admin_create` | `/super-admin/admins` | POST | `sp_super_admin_create` |
| `super_admin_update` | `/super-admin/admins/{user_id}` | PUT | `sp_super_admin_update` |
| `super_admin_delete` | `/super-admin/admins/{user_id}` | DELETE | `sp_super_admin_delete` |
| `super_admin_status` | `/super-admin/admins/{user_id}/status` | PATCH | `sp_super_admin_status` |

Verified 2026-11-25: built, activated and tested end to end in Postman with OIC Basic auth + `X-QSPARK-Actor-Id: 1`. Add `X-QSPARK-Actor-Id` as a Custom Request Header on all four operations; OIC drops it from operations that do not declare it, and the wrapper then returns 401. Request maps need `P_DUMMY=0`, `P_ACTOR_ID` from the header, `P_PATH` as JSON with lowercase `user_id`, `P_PAYLOAD` from the body (empty for DELETE), and `P_TOKEN` blank. `P_PAYLOAD` must use `local-name()` matches with capitalised alternatives for the generated request elements. Response maps must map `OutputParameters/P_JSON → data`. Editing the trigger after the maps were built reset `Map to sp_super_admin_create`, so re-check all input maps after any trigger change.

## Per-operation checklist (repeat for each row)

1. Operation name / description / resource URI / verb from matrix.
2. Tick request payload + response; leave parameters/CORS/JWT unless a `{param}` exists.
3. Custom request header `X-QSPARK-Actor-Id` (plus token for `login`).
4. Standard response headers.
5. Invoke `Qspark Database` → `QSPARK_OIC_WRITE.<wrapper>` with the 6 params.
6. Global fault handler → `{"code":500,"error":"..."}`.
7. Save → Activate → record the project endpoint URL.

Build each integration fresh. Do not re-add operations to an existing one — that caused `ICS-18122`.

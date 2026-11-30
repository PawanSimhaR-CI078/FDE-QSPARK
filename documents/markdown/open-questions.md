# QSPARK — Open Questions and Decision Register

This file prevents the AI from inventing business rules. **Confirmed** requires an explicit user answer. **In effect** means the code currently does this as a safe, reversible default — confirm or change it.

## Resolved technical questions

### Q1. CSRF protection scheme — RESOLVED (12 Nov 2026)
Implemented with Flask-WTF `CSRFProtect`. Every non-GET request requires a token, delivered as `<meta name="csrf-token">` and sent by `QS` as `X-CSRFToken` (or as the `csrf_token` form field for HTML posts). No route is exempt. Missing/invalid tokens return HTTP 400 with `csrf: true`; the attempt is logged. Tokens last for the session (`WTF_CSRF_TIME_LIMIT = None`). Verified by `tests/test_security.py`.

### Q2. Tailwind delivery for production — RESOLVED (12 Nov 2026)
The CDN script was removed. Tailwind v3.4.17 is compiled by the standalone `tools/tailwindcss.exe` into `src/static/css/tailwind.css`, which `base.html` links before `app.css`. Content paths: `src/templates/**/*.html`, `src/static/js/**/*.js`. Rebuild with:
`.\tools\tailwindcss.exe -c tailwind.config.js -i src\static\css\tailwind.input.css -o src\static\css\tailwind.css --minify`
No Node/npm, no bundler, no framework.

### Q10. System-change audit viewer — RESOLVED (26 Nov 2026)
`oracle/12_audit_log.sql` adds a read-only ORDS GET handler returning the latest 20 system-control audit rows. `GET /api/system/super-admin/audit-log` is Super Admin only; the System page table now renders real rows instead of the placeholder, including action, before/after values and actor. Oracle re-checks `users.role`, so the query actor value is not trusted. No OIC change is involved. Verified live: ORDS GET and Flask route both returned `200` with 14 rows.

### Q7. Physical QR scanning — BLOCKED, not a business question
The camera path uses `getUserMedia` and the same `/api/qr/scan` backend as manual entry. On 27 Nov 2026 the user completed a booking and a scan that returned `Entry granted`; slot B1-12 became `OCCUPIED` for `QSP-20261127-072104932009-613DE730`. The user did not say whether the camera decoder or manual reference entry was used, so camera decoding remains unverified and no device is available here. The second (EXIT) scan is also unverified. Manual reference entry is validated server-side but is not cryptographic QR proof. Recorded in `test-results.md`. On 30 Nov 2026, after the earlier cancelled `run.py` attempt, the server was confirmed listening on `127.0.0.1:5000` with `HTTP 200` for `/login`. That bind is localhost-only, so the pending phone test still needs a LAN/HTTPS instance, camera permission, a fresh booking QR, both ENTRY and EXIT responses, and wallet balance before/after.

## Other technical notes

### Q9. CEH app-name and `instance_id` source — both resolved 25 Nov 2026
The shared CEH requires a case-sensitive `{app-name}` in the path and, from V1.0.1, an `instance_id` in the body.

**App name:** `QSPARK`, confirmed by direct probe (`common_error_log` row 87) and INT01 real fault (row 88). All INT01 CEH maps hardcode this literal; mapping it from the fault errorCode logged under `406` instead.

**`instance_id` source — resolved 25 Nov 2026:** drag `Integration Metadata → Metadata Details → Runtime Details → Instance ID` in the CEH request Map. The generated expression is `$self/nsmpr1:metadata/nsmpr1:runtime/nsmpr1:instanceId` (the `nsmpr1` prefix is generated per map). Applied in all three INT01 CEH maps; forced faults produced log rows 130/131 (`QSPARK | 406`) with real ids `yUht7OjOEfGnauXizVD_8w` and `2Vyjx-jOEfGSG7t0hlSRHQ`. The old `$tracking_var_3` mapping logged `1` (row 128). Use this metadata source if CEH is later extended to INT02–INT08; that wiring is deferred by user decision (2026-11-25). New finding: rows 130/131 have blank `CREATED_BY`, so the `user` mapping (changed away from `$tracking_var_3`) still needs correction in all three maps — recheck the `X-QSPARK-Actor-Id` source expression.

## In effect — previously open, now decided by the implementation

| Was | Current behavior | Source |
|---|---|---|
| Q1 Booking start time | Customer picks a date and drags two handles or types entry/exit times (05:00–23:00, 15-minute steps, same day, at least 15 minutes apart); duration is derived from those times and the hold payload still sends `booked_from` / `booked_until` | `booking.html`, `POST /api/bookings/hold` |
| Q2 Pricing / booking window | Rates live in `vehicle_types` and are seeded from legacy values; Super Admin owns them. Admin sees them read-only | `admin_master.html`, `src/api/admin.py` |
| Q3 Layout and starting balance | Floors/slots are seed data, not hard-coded; a new walk-in customer starts at ₹1,000 and Super Admin can change floors and slots | `schema.sql`, `seed` |
| Q5 Admin wallet adjustment | Admin may adjust **customer** wallets only; any other account requires SUPER_ADMIN. Every adjustment is confirmed, signed, ledgered and audited | `src/api/admin.py`, `src/api/super_admin.py` |
| Q6 Refund vs collection | Refund credits the customer and debits the Super Admin in the same transaction, with a `REFUND_REVERSAL` revenue row; history is never rewritten | `src/api/bookings.py` |
| Q8 "Delete user" | Always logical (`account_status = 'DELETED'`); history and bookings survive | `src/api/admin.py`, `src/api/super_admin.py` |
| Q9 "Reserved" slot | Administrative `ADMIN_RESERVED` and live `RESERVED` (held/confirmed booking) are distinct; both read as unavailable to customers | `_LIVE_STATUS_SQL` in `src/api/slots.py` |
| Q10 Customer spotlight on `/super-admin/analytics` | Aggregated in the browser from `GET /api/admin/bookings` (one request, all rows) instead of a server aggregate. "Regular" = most non-cancelled bookings; "highest paying" = confirmed/completed `estimated_amount`. This bends the "client never computes financial results" rule, so it is a shortcut, not a decision: move to an ORDS read handler if bookings grow or net revenue is needed. | `loadCustomers` in `src/templates/super_admin_analytics.html` |

## Confirmed decisions

### Q3. Report definitions — CONFIRMED (27 Nov 2026, user-delegated)
User delegated the choice on 27 Nov 2026; the implemented definitions stand: **Occupancy per floor** and **Revenue per floor**, both streamed from real rows. No hourly heat-map rows and no vehicle-type breakdown. Full field lists, filters and CSV groupings are in `api.md` under `/api/admin/reports/*`. No code change.

### Q6. Overtime settlement confirmation — CONFIRMED (27 Nov 2026, user-delegated)
Automatic debit at exit scan stands: overtime is debited in the same transaction as EXIT and shown to staff; insufficient balance returns 409 `EXIT_BLOCKED` with hours, amount and balance. No customer approval screen is added. No code change.

### Q8. QR decoding fallback — CONFIRMED (27 Nov 2026, user-delegated)
Keep the implemented decode chain: feature-detected native `BarcodeDetector`, then the already-bundled local `jsQR` (`src/static/js/vendor/jsqr.min.js`), then manual reference entry. No CDN/npm dependency. All paths hit the same server-side `/api/qr/scan`. This was already implemented; docs were corrected on 27 Nov 2026, no code change.

### Q5. OFFLINE scope — CONFIRMED (27 Nov 2026)

OFFLINE blocks new customer holds and confirmations (`HTTP 503`) and shows a paused notice on the booking page. User confirmed: **only customer booking writes are blocked**. QR entry/exit, wallet adjustments, walk-in registration, floor/slot control, admin reads and all Super Admin controls stay live so nobody is stranded inside and money can still be settled. The earlier wording in `project-spec.md` §5 and `technical-spec.md` §11 that called for blocking Admin operational writes is superseded by this decision; no code change is needed.

### Q4. Walk-in customer activation — CONFIRMED (26 Nov 2026)

`POST /api/admin/users` creates a `CUSTOMER` with `account_status = 'PENDING'`, no password hash and a generated username. `PENDING` accounts cannot log in and no activation flow exists. User confirmed: **walk-ins stay staff-managed** — Admin books on the customer's behalf; no self-service login is issued. No initial password, activation link or plaintext/default credential is created, so no code change is needed. Reopen only if self-service walk-in login becomes a requirement.

### OIC-only data access — CONFIRMED (19 Nov 2026)

CEO directive relayed by the user: **every procedure, table, view and database object must be called from OIC only**. Recorded as the V3 goal in `VERSION 3.0/GOAL V.3.0.md`.

**CTO revision (19 Nov 2026), scope re-confirmed and extended 20 Nov 2026:** every GET stays on ORDS only except `QSPARK_SLOTS_READ_V1`, the one OIC child that reads slot availability through `QSPARK ORDS` for the booking microservice; POST/PUT/PATCH/DELETE go through OIC only (including login and QR scan); all OIC objects live in one project `QSPARK Management System`. The old Phase A/B OIC-fronts-ORDS design is superseded. **CEO directive (20 Nov 2026):** one functional flow — booking — is a microservice: parent `QSPARK_BOOKING_FLOW_V1` with child integrations and per-scope error handling; errors bubble to the parent handler. Other domains stay individual pass-through integrations. No notify/email scope; the parent returns a structured error and downstream audit handling is not ours. Final inventory: 3 connections (all created), 8 integrations, 33 operations. **User requirement (20 Nov 2026): writes must switch between ORDS and OIC at any time via `WRITE_BACKEND=ORDS|OIC` (default `ORDS`), with no code change.** ORDS write handlers must stay live for rollback; never delete them. See `VERSION 3.0/OIC-INTEGRATION-MAP.md`.

**Implementation decision (26 Nov 2026, user-confirmed scope):** the selector lives in `qspark_system_settings.WRITE_BACKEND` with an environment hard override, not in env alone, so a Super Admin can switch without a redeploy. Login/re-auth, page access, system status and the selector itself remain on ORDS for recovery; other writes follow the selector. Flask calls only the 31 pass-through operations on `INT03`–`INT08`; `INT01` is not called from Flask because it holds and confirms together and breaks the existing frontend contract. IAM accepts the `client_credentials` grant only with HTTP Basic client auth and `scope` in the body; `src/services/oic.py` was updated to match on 26 Nov 2026.

**Transport decision (26 Nov 2026):** the step-up password and confirmation word are stripped after the server gate and never forwarded to ORDS or OIC. Flask reads the stored selector with `X-QSPARK-Internal-Token` in the request header, not in the URL query string. ORDS binds that header with `ORDS.DEFINE_PARAMETER` after live testing showed the OWA CGI variable was not reaching the handler. The user re-ran `oracle/11_write_backend_setting.sql` after the binding change, and the header GET then returned `200 {"write_backend":"ORDS"}`. The IAM token endpoint, a direct OIC trigger and a full Flask-to-OIC business write (no-op profile save, `200`) were verified live on 26 Nov 2026. The system-change audit viewer was deployed and verified the same day.

### ORDS super-admin PUT failure — ROOT CAUSE CONFIRMED (27 Nov 2026)

`PUT api/super-admin/floors/:floor_id` returned `555 / ORDS-25001` because ORDS binds `:body` as CLOB and the handler passed it straight to `qspark_audit(..., p_new VARCHAR2, ...)`. The user replaced only that argument with `v_st` in the deployed handler and the same Postman request returned success. `oracle/08c_ords_writes.sql` now uses `DBMS_LOB.SUBSTR(:body, 4000, 1)` in all six affected audit calls (users, cancellation rules, admins, floors, slots); the user then confirmed a floor update through the application's infrastructure page also succeeded; the other five deployed copies still need the script re-run. The Flask floor route keeps its alias fallback until that redeploy is confirmed, so the application test did not exercise the repaired super-admin handler. Separately, `api/bookings/hold` had the same class of fault: repeated `:body` binds returned NULL; the deployed fix reads `:body_text` once into `v_body VARCHAR2(4000)`. Separately, the OIC floor update reports success for a nonexistent floor id.

No question is marked confirmed without an explicit user answer. Record the answer and date here, then update `project-spec.md`, `technical-spec.md` and the code in the same change.

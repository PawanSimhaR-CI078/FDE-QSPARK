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
The camera path uses `getUserMedia` and the same `/api/qr/scan` backend as manual entry. No camera device is available in this environment, so real-device scanning is untested. Manual reference entry works and is validated server-side, but it is not cryptographic QR proof. Recorded in `test-results.md`.

### Q8. Automatic QR decoding needs the native `BarcodeDetector` API — OPEN
The camera preview, the camera lifecycle and manual reference entry work in every browser, but decoding a QR from the video stream uses the native `BarcodeDetector` API. It is feature-detected (`typeof window.BarcodeDetector === 'function'`); when it is missing the camera keeps running and the operator types the reference into the manual form, which hits the identical server-side endpoint. Firefox does not implement the API, and Chrome/Edge expose it only on some platforms and origins.

**Question:** should a JS decoder (for example `jsQR`) be bundled locally so scanning works in every browser, or is manual reference entry an acceptable operating model at the gate?

**Safe default in effect (agent-observed, not user-confirmed):** manual reference entry as the fallback; no CDN runtime dependency and no npm/bundler step is introduced.

## Open questions

### Q3. Exact report definitions
Report 1 — **Occupancy per floor** (`GET /api/admin/reports/occupancy`, `…/occupancy-csv`, SUPER_ADMIN for CSV):
per floor, `total_slots` = all rows in `parking_slots`, `occupied_slots` = slots whose live status is `RESERVED` or `OCCUPIED` (held/confirmed booking or entry event), `occupancy_percent` = `round(100 × occupied / total, 2)` (0 when no slots). Optional `date_from`/`date_to` (`YYYY-MM-DD`) keep only floors that have at least one booking whose `booked_from` date falls in range; no default range means all floors. `booking_count` is not part of this report despite the endpoint docstring saying "heat-map": there are no hourly rows.

Report 2 — **Revenue per floor** (`GET /api/admin/reports/revenue`, `…/revenue-csv`): driven by `revenue_collections` (all collection types), grouped by floor. `booking_count` = distinct bookings with collections, `total_revenue` = sum of `revenue_collections.amount`, `net_revenue` = sum with `REFUND_REVERSAL` subtracted, `grand_total` = sum of per-floor `total_revenue`. Date filter compares `DATE(revenue_collections.created_at)`. The CSV variant groups by floor **and** `collection_type`. `GET /api/admin/reports/revenue-summary` (SUPER_ADMIN) groups `revenue_collections` by `collection_type` using `DATE(created_at)`.

**Updated 2026-11-15:** previously filtered to `COMPLETED` bookings only, which always returned empty rows because revenue is collected at confirmation (wallet debit), not at exit. Now reports all collections regardless of booking status.

**Question:** Are these the two required reports as worded, or should report 1 use hourly heat-map rows and report 2 a vehicle-type breakdown?

**Safe default in effect (agent-observed, not user-confirmed):** the definitions above, streamed from real rows; not changed in this release.

### Q6. Overtime settlement confirmation
On exit the gate scan debits the overtime from the customer wallet in the same transaction and records EXIT; exit is refused (409 `EXIT_BLOCKED`) with hours, amount and balance when the wallet cannot cover it.

**Question:** Is an automatic debit at scan acceptable, or must the customer approve the amount on screen first?

**Safe default in effect (agent-observed, not user-confirmed):** automatic debit, blocked on insufficient balance, amount shown to staff.

### Q9. CEH app-name and `instance_id` source — both resolved 25 Nov 2026
The shared CEH requires a case-sensitive `{app-name}` in the path and, from V1.0.1, an `instance_id` in the body.

**App name:** `QSPARK`, confirmed by direct probe (`common_error_log` row 87) and INT01 real fault (row 88). All INT01 CEH maps hardcode this literal; mapping it from the fault errorCode logged under `406` instead.

**`instance_id` source — resolved 25 Nov 2026:** drag `Integration Metadata → Metadata Details → Runtime Details → Instance ID` in the CEH request Map. The generated expression is `$self/nsmpr1:metadata/nsmpr1:runtime/nsmpr1:instanceId` (the `nsmpr1` prefix is generated per map). Applied in all three INT01 CEH maps; forced faults produced log rows 130/131 (`QSPARK | 406`) with real ids `yUht7OjOEfGnauXizVD_8w` and `2Vyjx-jOEfGSG7t0hlSRHQ`. The old `$tracking_var_3` mapping logged `1` (row 128). Use this metadata source if CEH is later extended to INT02–INT08; that wiring is deferred by user decision (2026-11-25). New finding: rows 130/131 have blank `CREATED_BY`, so the `user` mapping (changed away from `$tracking_var_3`) still needs correction in all three maps — recheck the `X-QSPARK-Actor-Id` source expression.

## In effect — previously open, now decided by the implementation

| Was | Current behavior | Source |
|---|---|---|
| Q1 Booking start time | Customer picks a date, a start time (05:00–23:00, 30-minute steps) and a duration (≤18 h); end time is derived server-side | `booking.html`, `POST /api/bookings/hold` |
| Q2 Pricing / booking window | Rates live in `vehicle_types` and are seeded from legacy values; Super Admin owns them. Admin sees them read-only | `admin_master.html`, `src/api/admin.py` |
| Q3 Layout and starting balance | Floors/slots are seed data, not hard-coded; a new walk-in customer starts at ₹1,000 and Super Admin can change floors and slots | `schema.sql`, `seed` |
| Q5 Admin wallet adjustment | Admin may adjust **customer** wallets only; any other account requires SUPER_ADMIN. Every adjustment is confirmed, signed, ledgered and audited | `src/api/admin.py`, `src/api/super_admin.py` |
| Q6 Refund vs collection | Refund credits the customer and debits the Super Admin in the same transaction, with a `REFUND_REVERSAL` revenue row; history is never rewritten | `src/api/bookings.py` |
| Q8 "Delete user" | Always logical (`account_status = 'DELETED'`); history and bookings survive | `src/api/admin.py`, `src/api/super_admin.py` |
| Q9 "Reserved" slot | Administrative `ADMIN_RESERVED` and live `RESERVED` (held/confirmed booking) are distinct; both read as unavailable to customers | `_LIVE_STATUS_SQL` in `src/api/slots.py` |
| Q10 Customer spotlight on `/super-admin/analytics` | Aggregated in the browser from `GET /api/admin/bookings` (one request, all rows) instead of a server aggregate. "Regular" = most non-cancelled bookings; "highest paying" = confirmed/completed `estimated_amount`. This bends the "client never computes financial results" rule, so it is a shortcut, not a decision: move to an ORDS read handler if bookings grow or net revenue is needed. | `loadCustomers` in `src/templates/super_admin_analytics.html` |

## Confirmed decisions

### Q5. OFFLINE scope — CONFIRMED (27 Nov 2026)

OFFLINE blocks new customer holds and confirmations (`HTTP 503`) and shows a paused notice on the booking page. User confirmed: **only customer booking writes are blocked**. QR entry/exit, wallet adjustments, walk-in registration, floor/slot control, admin reads and all Super Admin controls stay live so nobody is stranded inside and money can still be settled. The earlier wording in `project-spec.md` §5 and `technical-spec.md` §11 that called for blocking Admin operational writes is superseded by this decision; no code change is needed.

### Q4. Walk-in customer activation — CONFIRMED (26 Nov 2026)

`POST /api/admin/users` creates a `CUSTOMER` with `account_status = 'PENDING'`, no password hash and a generated username. `PENDING` accounts cannot log in and no activation flow exists. User confirmed: **walk-ins stay staff-managed** — Admin books on the customer's behalf; no self-service login is issued. No initial password, activation link or plaintext/default credential is created, so no code change is needed. Reopen only if self-service walk-in login becomes a requirement.

### OIC-only data access — CONFIRMED (19 Nov 2026)

CEO directive relayed by the user: **every procedure, table, view and database object must be called from OIC only**. Recorded as the V3 goal in `VERSION 3.0/GOAL V.3.0.md`.

**CTO revision (19 Nov 2026), scope re-confirmed and extended 20 Nov 2026:** every GET stays on ORDS only except `QSPARK_SLOTS_READ_V1`, the one OIC child that reads slot availability through `QSPARK ORDS` for the booking microservice; POST/PUT/PATCH/DELETE go through OIC only (including login and QR scan); all OIC objects live in one project `QSPARK Management System`. The old Phase A/B OIC-fronts-ORDS design is superseded. **CEO directive (20 Nov 2026):** one functional flow — booking — is a microservice: parent `QSPARK_BOOKING_FLOW_V1` with child integrations and per-scope error handling; errors bubble to the parent handler. Other domains stay individual pass-through integrations. No notify/email scope; the parent returns a structured error and downstream audit handling is not ours. Final inventory: 3 connections (all created), 8 integrations, 33 operations. **User requirement (20 Nov 2026): writes must switch between ORDS and OIC at any time via `WRITE_BACKEND=ORDS|OIC` (default `ORDS`), with no code change.** ORDS write handlers must stay live for rollback; never delete them. See `VERSION 3.0/OIC-INTEGRATION-MAP.md`.

**Implementation decision (26 Nov 2026, user-confirmed scope):** the selector lives in `qspark_system_settings.WRITE_BACKEND` with an environment hard override, not in env alone, so a Super Admin can switch without a redeploy. Login/re-auth, page access, system status and the selector itself remain on ORDS for recovery; other writes follow the selector. Flask calls only the 31 pass-through operations on `INT03`–`INT08`; `INT01` is not called from Flask because it holds and confirms together and breaks the existing frontend contract. IAM accepts the `client_credentials` grant only with HTTP Basic client auth and `scope` in the body; `src/services/oic.py` was updated to match on 26 Nov 2026.

**Transport decision (26 Nov 2026):** the step-up password and confirmation word are stripped after the server gate and never forwarded to ORDS or OIC. Flask reads the stored selector with `X-QSPARK-Internal-Token` in the request header, not in the URL query string. ORDS binds that header with `ORDS.DEFINE_PARAMETER` after live testing showed the OWA CGI variable was not reaching the handler. The user re-ran `oracle/11_write_backend_setting.sql` after the binding change, and the header GET then returned `200 {"write_backend":"ORDS"}`. The IAM token endpoint, a direct OIC trigger and a full Flask-to-OIC business write (no-op profile save, `200`) were verified live on 26 Nov 2026. The system-change audit viewer was deployed and verified the same day.

No question is marked confirmed without an explicit user answer. Record the answer and date here, then update `project-spec.md`, `technical-spec.md` and the code in the same change.

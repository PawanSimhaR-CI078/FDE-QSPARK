# QSPARK — Test results

Only commands actually executed (Windows, `.\.venv\Scripts\python.exe`) are recorded here. Base results are from 12 Nov 2026; the 19 Nov 2026 session is recorded at the end of this file. Sections are dated history. The newest dated section at the end of the file is the current result; older lines are not re-run claims.

## Release-readiness run (current implementation)

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **109 passed, 3 skipped, 1 failed** (148 s) — the single failure is `test_qr_generation_requires_confirmed_booking` caused by a missing `PIL` module in the environment; it passes once `pillow` is installed |
| `.\.venv\Scripts\python.exe -m pytest tests/test_security.py -q` | **13 passed** (35 s) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_financial.py -q` | **9 passed** (31 s) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_booking_safety.py -q` | **9 passed** (31 s) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_system.py -q` | **38 passed** (2 min 10 s) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_qr_flow.py -q` | **9 passed** (27 s) |
| ~~`tests/test_frontend.py`~~ | Historical claim only — file is absent in this checkout; see 30 Nov 2026 section below |
| `.\.venv\Scripts\python.exe -m pytest tests/test_e2e.py -q` | **4 passed** (24 s) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py -q` | **3 passed** (1 min 03 s) — Chromium, Firefox, WebKit |
| `.\.venv\Scripts\python.exe -m pytest tests/test_a11y.py -q` | **skipped** in this environment — no Playwright browser binaries installed; not a test failure |
| Production smoke: `waitress-serve --listen=127.0.0.1:5093 --call app:create_app` with `APP_ENV=production` | `GET /health` → `{"service":"QSPARK","status":"ok"}` |

## Manual verification (this session, no pytest run)

Only smoke checks actually performed against `database/parking_local.db` are listed; no pytest suite was run in this session.

- `POST /api/auth/login` as `pawan.simha`/`pawan.simha` → 200, user_id 1 (Super Admin).
- `POST /api/auth/login` as `jeswin`/`JESW@0099` → 200, user_id 50 (CUSTOMER).
- `GET /api/slots/vehicle-types` → 2 items (2-Wheeler ₹5/hr, 4-Wheeler ₹10/hr).
- `GET /api/slots/availability?floor_id=1` → 64 slots (B1).
- `PUT /api/admin/users/<id>` `{account_status:'BLOCKED'|'ACTIVE'}` → 200 (admin customers status toggle).
- `PRAGMA foreign_key_check` → 0 issues after all CSV imports and user renumber.
- Imported: users (50), floors (4), vehicle_types (2), parking_slots (256), bookings (49), wallet_transactions (111), cancellation_rules (4), revenue_collections (49), booking_events (98).

### Flask → ORDS proxy verification (2026-11-16, against `NOV_2026_BATCH` via ORDS)

All checks performed through `http://localhost:5000` → `src/services/ords.py` → `ords/nov_2026_batch/qsparking/api/v3/`:

- `GET /health` → 200 `{"service":"QSPARK","status":"ok"}` (Flask-native, bypasses ORDS)
- `GET /api/system/status` → 200 `{"system_status":"ONLINE"}` (proxied to ORDS)
- `GET /api/slots/floors` → 200 JSON items (B3 53/64 available, B1 45/64 available, …)
- `GET /api/slots/vehicle-types` → 200 JSON items (2-Wheeler ₹5/hr, 4-Wheeler ₹10/hr)
- `GET /api/admin/bookings` → 200 `{"items":[…56 items], total:56}` (RETURNING CLOB fix confirmed; payload ~24 KB, no ORA-40478)
- `GET /api/admin/users` → 200 `{"items":[…51 users]}` (no password_hash leaked)
- `GET /api/admin/dashboard` → 200 `{total_slots:256, available_slots:211, reserved_slots:42, occupied_slots:2, …}`
- `POST /api/auth/login` (CSRF token from `/login` meta tag + session cookie) → 200 user object, wallet_balance 20115.0
- Protected GET without session cookie → 401 `{"code":401,"error":"Authentication required"}`
- POST without `X-CSRFToken` → 400 `{"csrf":true}`
- POST handlers (direct ORDS check): `api/bookings/NOPE/confirm` → `{"code":404,"error":"Booking not found"}` (no 555); `api/admin/users` empty body → `{"code":400,"error":"full_name, phone, username and password_hash are required"}` (proves `:body` parsed via `p_mimes_allowed='application/json'`)
- `oracle/08a`→`08b`→`08c` re-run → `HANDLER_COUNT 66`, zero compiler errors. Running `08a` alone deletes handlers (404 until `08b`+`08c` re-run).

### ORDS 555 fixes (2026-11-16)

The following handlers were returning ORDS status 555 (unhandled exception / HTML error page) until the script fixes were applied. All are now returning HTTP 200 with valid JSON:

| Handler | Bug | Fix |
|---|---|---|
| `POST /api/bookings/hold` | `EXTRACT(HOUR FROM CAST(v_from AS DATE))` — `EXTRACT(HOUR` requires a `TIMESTAMP`, not `DATE` | Removed redundant `CAST(... AS DATE)`, now `EXTRACT(HOUR FROM v_from)` |
| `POST /api/qr/scan`, `POST /api/admin/qr/scan` | `CAST(x AS TIMESTAMP(0))` — precision not allowed in `CAST` syntax | Changed to `CAST(x AS TIMESTAMP)` |
| `GET /api/bookings/:ref` | Extra `)` in scalar-subquery `RETURNING CLOB` | Removed trailing `))` |
| `GET /api/admin/reports/occupancy` | Extra `)` after inline view `ORDER BY` | Removed trailing `)` |
| `GET /api/super-admin/analytics/floor-heatmap` | Extra `)` after inline view `ORDER BY` | Removed trailing `)` |
| `?actor_role=` privilege-escalation | Query param `?actor_role=SUPER_ADMIN` trusted from client; now derived from `qspark_users` row | Removed `v_role := NVL(:actor_role, 'CUSTOMER')` from DECLARE; role derived from DB row |

All six handlers now return 200 JSON instead of 555. The compile sweep (`DBMS_SQL.PARSE` over all module handlers) confirms `handlers with compile errors: 0`.

Not yet verified: full money-flow write vertical through Flask (hold → confirm → cancel → reconciliation). See `oracle conversation with AI.md` §16.

## Baseline before this change (historical)

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | 74 passed (4 min 07 s) |
| ~~`tests/test_frontend.py`~~ | Historical claim only — file is absent in this checkout |
| `.\.venv\Scripts\python.exe -m pytest tests/test_e2e.py -q` | 4 passed |

The 74-test baseline is unchanged behaviourally; all of those tests still pass. The suite grew because of the new security, financial, allocation, QR, accessibility and cross-browser files.

## Suites

- `tests/test_system.py` + existing backend modules — schema (11 tables, mandatory audit columns), auth, booking, wallet, QR/events, reports, system toggle.
- ~~`tests/test_frontend.py`~~ — historical description only; the file is absent in this checkout. Frontend route contracts are covered by the full suite and the browser suites; audit regressions live in `tests/test_frontend_audit.py`.
- `tests/test_security.py` — CSRF missing/invalid/valid on login, hold, Admin slot PATCH and Super Admin floor POST; HTML logout form token; GET needs no token; security headers; cookie flags; `MAX_CONTENT_LENGTH`; production `SECRET_KEY` guard; no CDN reference and compiled CSS served (13 tests).
- `tests/test_financial.py` — balanced ledger/revenue postings; rollback when the Super Admin credit fails mid-transaction; insufficient funds leaves `HELD`; duplicate confirm charges once; overtime charged once and completes the booking; unaffordable overtime blocks exit without charging; concurrent confirms produce one `200` and one `409`; concurrent adjustments lose no updates; reconciliation invariants after mixed activity (9 tests).
- `tests/test_booking_safety.py` — inactive floor/slot, `ADMIN_RESERVED`, maintenance rejected at hold; confirm revalidates closed floor, out-of-service slot and overlapping bookings; active session cannot be cancelled; occupied slot cannot be released by Admin or re-stated by Super Admin; overlapping holds serialise to one `201` (9 tests).
- `tests/test_qr_flow.py` — unauthenticated scan, unknown reference, HELD/cancelled/expired booking rejected, foreign customer 403, second scan = EXIT, third = 409 with no extra ledger rows, slot returns to `ACTIVE`, QR generation only for confirmed bookings (9 tests).
- ~~`tests/test_frontend_wiring.py`~~ — historical description only; the file is absent in this checkout. `tests/test_frontend_audit.py` now enforces the surviving audit invariants: escaped interpolations, no inline hex colours, no dead classes, touch-target sizing, explicit error states and step-up dialog submit.
- `tests/test_a11y.py` — axe-core on all 18 authenticated pages (Customer, Admin, Super Admin); asserts zero violations.
- `tests/test_browsers.py` — Chromium, Firefox and WebKit: login for all three roles, dashboard title, booking vehicle picker, 320 px and 1440 px `/dashboard` with ≤1 px horizontal overflow, no uncaught page errors.
- `tests/test_e2e.py` — full browser workflows on Chromium: customer booking → wallet → cancel; Admin walk-in/slot/QR/analytics; Super Admin admin+wallet+floor+CSV+DB view+system toggle; responsive admin table.

## Browser console / network

Captured via `pageerror` and `console` listeners in the E2E suite. No uncaught JavaScript exceptions. The only non-2xx response observed is the intentional `POST /api/qr/scan → 404` for a fake reference, which the test asserts renders "Unknown booking". The Tailwind CDN production warning is gone because the CDN was removed; `src/static/css/tailwind.css` is served locally.

## Accessibility results

Initial axe audit found serious `color-contrast` on `.page-subtitle`, `link-in-text-block` on inline links, `definition-list` structure on the profile page, and a scrollable-region keyboard issue on the Super Admin DB viewer. Fixed by darkening `--muted` to `#475569`, underlining links inside paragraphs, using `dt`/`dd` groups, and adding `tabindex="0" role="region"` to the table wrapper. After the fixes, all 18 pages report zero violations at the default axe ruleset. Not audited: colour-blind simulation, screen-reader output on real assistive technology, Lighthouse scores (Lighthouse is not installed in this environment).

## Known gaps / not covered

- **QR decoding chain.** The camera preview and lifecycle work independently of decoding. Automatic decoding tries the native `BarcodeDetector` first, then the locally vendored `jsQR` (`src/static/js/vendor/jsqr.min.js`, loaded by `qr_scan.html`), then manual reference entry. No CDN or npm/bundler is used. All three paths send the reference to the same server-side `/api/qr/scan`. User confirmed the chain on 27 Nov 2026 (`open_questions.md` Q8); docs had incorrectly described it as native-only and were corrected. Real-camera verification is still pending (`test-results.md` Q7).
- **Physical camera QR scanning is untested.** No camera device exists in this environment. `getUserMedia` permission handling, secure-context detection and the decoder feature detection are covered by unit tests over the rendered page, but no real scan has been performed. Manual reference entry works and is validated server-side, but it is not cryptographic QR proof.
- **No Safari, iOS, Android or Edge-channel run.** Playwright WebKit 27.2 is a proxy engine, not Safari; Chromium covers Chrome/Edge rendering only approximately.
- Overtime exit-block and overtime settlement are covered by API tests, not by a browser flow.
- Lighthouse was not run; axe-core was.
- No load, soak or multi-instance concurrency test. Oracle single-schema; one app process is assumed.
- Backup/restore procedure is documented and a hot backup command was exercised, but no full restore drill was performed against a production-sized database.

---

## Refresh notes (15 Nov 2026)

Historical note (15 Nov 2026): at that time no automated test suite existed in the repository (`tests/` directory was absent), so no pytest runs were executed during that refresh. The changes in that refresh (slot hover tooltip, floor status bars, analytics heat maps, donut/line charts, revenue report fix, comprehensive DB/API reference) were verified manually via browser inspection against the running dev server (`http://127.0.0.1:5000`) and via the Flask test client for endpoint responses. DB integrity check (`PRAGMA integrity_check`) returned `ok` and `PRAGMA foreign_key_check` returned no violations. Automated suites were added later; see the 30 Nov 2026 frontend-audit section below.

---

## Page-access RBAC (17 Nov 2026)

Historical note (17 Nov 2026): at that time no pytest suite existed in the repository (`tests/` was absent), so verification used a purpose-written
self-check plus a live server smoke test. Both were executed. Automated suites were added later; see the 30 Nov 2026 frontend-audit section below.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m py_compile app.py src/core/rbac.py src/api/system.py src/api/auth.py tools/check_page_access.py` | clean |
| `.\.venv\Scripts\python.exe tools\check_page_access.py` | **34 checks, ALL CHECKS PASSED** |

`tools/check_page_access.py` covers: default-on matrix, per-role denial, per-role independence,
SUPER_ADMIN bypass, unknown page keys, landing-order fallback, zero-enabled-page landing, fail-open
on ORDS outage, page count (18), switch count (17), 403 on a disabled page, nav hiding, wallet-chip
hiding, `/` resolving to a live page, role guard on the matrix screen, 17 rendered switches, and
PATCH shape validation.

### Live server smoke test (port 5055, real ORDS)

| Actor | Pages | Result |
|---|---|---|
| `pawan.simha` SUPER_ADMIN | /dashboard, /booking, /wallet, /admin/slots, /super-admin/* | all 200, rendered |
| `karan.tulsani` CUSTOMER | /dashboard, /booking, /wallet, /bookings/my, /profile | all 200, rendered |
| `karan.tulsani` CUSTOMER | /admin/slots, /super-admin/access, GET /api/system/page-access | 403 |
| `vivek` ADMIN | /admin/dashboard, /admin/slots, /admin/qr-scan, /admin/master, /wallet | all 200, rendered |
| `vivek` ADMIN | /super-admin/access | 403 |

### Not verified

- No browser automation run (no Playwright suite in this repo); the matrix page was verified by
  server-rendered HTML assertions, not by clicking.
- `aditya`/`aditya` returns 401; `vivek`/`vivek` was used for the ADMIN checks.

### Update — handlers deployed and verified end to end (17 Nov 2026)

`oracle/08e_ords_page_access.sql` was run in SQL Developer (three blocks, no errors). Every check
below passed against the live database:

| Check | Result |
|---|---|
| `GET` as Super Admin | `{"items":[]}` |
| `PATCH` wallet OFF for CUSTOMER | `{"updated":1}` |
| `GET` after save | row present, `updated_by: Pawan Simha R` |
| `PATCH` role `SUPER_ADMIN` | `400 role must be CUSTOMER or ADMIN` |
| `PATCH` unknown page key | `400 unknown page_key for ADMIN: nonexistent` |
| `PATCH` admin page for CUSTOMER | `400 page_key not available to CUSTOMER` |
| `PATCH` all customer pages OFF | `400 CUSTOMER must keep at least one enabled page`, no rows written |
| `PATCH` as user 5 with spoofed `actor_role=SUPER_ADMIN` | `403 Super Admin only` |
| CUSTOMER `/wallet` while disabled | 403, "disabled for your role" |
| CUSTOMER dashboard while disabled | 200, nav link and wallet chip hidden |
| CUSTOMER `/` while disabled | 302 → `/booking` |
| Super Admin `PATCH` wallet ON via Flask | 200; customer `/wallet` 200 immediately (cache invalidated) |
| Empty batch / `SUPER_ADMIN` role via Flask | 400 with readable messages |

Two bugs were found and fixed during this verification:

1. The ORDS `GET` handler required `SUPER_ADMIN`, but every page render reads the matrix to build
   the sidebar. A customer read returned `401` inside an HTTP 200 body, which the loader treated as
   "unreadable → fail open", so disabled pages still served. The handler now allows any
   authenticated user to read (writes stay Super Admin only), and `rbac.load()` treats a body-level
   `code` as a failure.
2. `rbac.load()` called ORDS without the actor, which produced the same silent fail-open. It now
   sends the session actor.

## Admin slots list (ORDS response size)

GET api/admin/slots returned 4 floor rows instead of 256 slots, then HTTP 555 for the unfiltered
list once the handler was corrected. Two separate defects:

1. The deployed handler for pi/admin/slots was bound to qspark_r_floors. Re-running
   `oracle/08b_ords_reads.sql` restored the qspark_r_slots binding.
2. qspark_json(CLOB) passed the whole body to HTP.p, which raises ORA-06502 above ~32 KB and
   surfaces as an ORDS user-defined resource error (555). The loor_id=1 filter (64 rows) fitted
   under the limit, so it hid the bug. oracle/08a_ords_helpers.sql now writes the CLOB in 32000-byte
   chunks with DBMS_LOB.SUBSTR; this affects every list endpoint, not just slots.

Verified after both fixes, as ADMIN (user 3):

| Request | Result |
| --- | --- |
| pi/admin/slots?floor_id=1 | 64 items |
| pi/admin/slots (no filter) | 256 items |
| pi/admin/floors | 4 items |

## Analytics heat map floor filter (17 Nov 2026)

`GET /api/slots/availability?floor_id=` ignored the floor: ORDS still ran the pre-filter handler,
because the `v_floor` edit in `oracle/08b_ords_reads.sql` was made after the last deploy of that
handler. Re-deploying the `api/slots/availability` handler fixed it.

The redeployed handler writes a bare JSON array, so `src/api/slots.py` now accepts a list as well as
`{"items": [...]}` (previously a list body produced `total: 0`). ORDS error bodies (`code` present)
are passed to `ords_response()` instead of being swallowed as an empty list.

Verified through the Flask test client (`create_app()`, real ORDS):

| Request | Result |
| --- | --- |
| `/api/slots/availability?floor_id=1` | 200, total 64, floors [1] |
| `/api/slots/availability?floor_id=2` | 200, total 64, floors [2] |
| `/api/slots/availability?floor_id=999` | 200, total 0 |
| `/api/slots/availability` | 200, total 256, floors [1,2,3,4] |

`vehicle_type_id` was accepted by the Flask route but not filtered in ORDS until 2026-11-23; the handler was then redeployed with the filter (see the INT02 section below).

## INT02 slot availability — DB, ORDS and OIC verification (23 Nov 2026)

Read-only checks in SQL Developer as `NOV_2026_BATCH`, then live endpoint tests:

| Check | Result |
| --- | --- |
| `USER_OBJECTS` for `QSPARK_V_SLOTS_LIVE`, `QSPARK_OIC_WRITE`, helpers and core tables | all `VALID` |
| `USER_PROCEDURES` for `QSPARK_OIC_WRITE` | 31 procedures present, including `SP_BOOKING_HOLD` and `SP_BOOKING_CONFIRM` |
| `USER_OBJECTS WHERE STATUS='INVALID'` | three recycle-bin `BIN$...` triggers and `PURE_PLSQL_SHA256` (`HEXTONUM` undeclared); `USER_DEPENDENCIES` returned no dependents — harmless leftovers, left unchanged |
| View counts for floor 1 | vehicle type 1: 24 AVAILABLE / 12 RESERVED / 2 OCCUPIED / 1 MAINTENANCE / 1 INACTIVE; vehicle type 2: 19 AVAILABLE / 4 RESERVED / 1 OCCUPIED |
| `ords_metadata` handler source query | `ORA-00942` — views not granted to this schema; verified the deployed handler through the live URL instead |

The deployed handler originally returned a bare 64-element array for `floor_id=1` and ignored `vehicle_type_id`. After redeploying the corrected `api/slots/availability` handler:

| Request | Result |
| --- | --- |
| ORDS `GET api/slots/availability?floor_id=1&vehicle_type_id=2` | `{"items":[...24 slots, all vehicle_type_id 2...],"floor_id":1,"vehicle_type_id":2,"total":24}` with `floor_status` and `color` |
| OIC Test console, same filters | 200 OK, all nodes ran; first attempt returned `items:[]` because both response samples had no item shape |
| OIC Test console after adding one full item to both samples | 200 OK, 40 items for floor 1 / vehicle type 1, all fields mapped |
| Postman against activated `SLOTS_AVAILABLE` endpoint, `floor_id=1&vehicle_type_id=2` | 200 OK, `total:24`, 24 items — verified by user after activation |

Build faults found and fixed: undeclared `ns23` prefix in the hand-pasted request mapper (`subLanguageExecutionFault`) — recreated in Designer; reply Map sourced the trigger request instead of `get_available_slots Response` — rebuilt; `"items":[]` samples produced no child fields — replaced with a one-item sample in both trigger and invoke.

## Super Admin customer spotlight + peak hours (17 Nov 2026)

Added to `/super-admin/analytics`, built only from the existing `GET /api/admin/bookings` response
(no new endpoint, no SQL). Verified in Chromium against the live ORDS data on port 5055:

- Most regular customer -> "Lalaji Gajera, 2 bookings, last 2026-11-09".
- Highest paying customer -> "Manprit, 1 booking, Rs 75.00 confirmed, last 2026-01-05".
- Peak booking hours -> 7 hour buckets (00, 05, 07, 08, 10, 11, 12) from the 58 bookings.
- Date filter 2020-01-01..2020-01-02 -> both cards "No paid bookings in this period", chart
  "No bookings in this period"; Reset restores the full-period values. Zero console or page errors.

Definition used: a booking counts as kept unless CANCELLED; booking value sums `estimated_amount`
for CONFIRMED/COMPLETED only, so HELD and cancelled rows add no money.

---

## Analytics procedure wiring + cleanup (19 Nov 2026)

Four Super Admin analytics procedures were DB-only leftovers with stale INVALID statuses. No pytest
suite exists in this repo (`tests/` is absent), so verification was done in SQL Developer as
`NOV_2026_BATCH` plus a Flask test-client smoke check.

| Check | Result |
|---|---|
| `ALTER PROCEDURE qspark_r_heatmap COMPILE` | VALID, `all_errors` empty |
| `CREATE OR REPLACE` for `qspark_r_overtime`, `qspark_r_overview`, `qspark_r_revenue` | all compiled, VALID |
| `ORDS.DEFINE_HANDLER` heatmap 22745 → `BEGIN qspark_r_heatmap(:actor_user_id); END;` | verified via `user_ords_handlers.source` |
| overtime 22744, overview 22743 → procedure calls | verified |
| `api/super-admin/analytics/revenue` 22746 → `qspark_r_revenue(...)` | verified |
| `api/admin/reports/revenue` 22738 → inline `floor_revenue`/`grand_total` | restored after an incorrect re-point; verified |
| `python -c "from app import create_app; ... test_client"` | `/login` 200, `/` 200, protected pages 302 (login redirect), 98 routes |

Cleanup (SQL Developer): deleted `probe8`–`probe17` templates + handlers (all POST), dropped
`qspark_probe`, uninstalled `python-docx==1.2.0`. Verified: 0 remaining probes, 0 `QSPARK_PROBE`,
57 templates and 70 handlers at that time in module `qsparking.api.v3`. See `VERSION 3.0/CleanUp V2.md`.

**Schema/ORDS inventory (2026-11-30, SQL Developer on `NOV_2026_BATCH`; final live state):** 11
tables, 1 view (`QSPARK_V_SLOTS_LIVE`), 65 named constraints (11 PK, 12 UNIQUE, 35 FK, 7 CHECK),
16 `IDX_QSPARK%` indexes plus 3 function-based UNIQUE indexes (`QSPARK_UQ_*`), 11 sequences,
15 enabled triggers (11 identity + 4 business), 2 packages (`QSPARK_API`: 6 functions + 1
procedure; `QSPARK_OIC_WRITE`: 31 public procedures + 2 private helpers `j`/`err`), 16 standalone
ORDS procedures and 5 ORDS functions. Module `qsparking.api.v3` has **59 templates / 73 handlers**
live; the repo scripts define **57 / 71**. The live extras are the unused `health` and
`system-status` probe templates with one GET handler each; the other 71 live handlers are product
handlers. Three read handlers (`slots`, `api/slots/floors`, `api/admin/master/slots`) are
`json/collection` with equivalent inline SQL live; `08b` keeps the `plsql/block` forms. Public
procedures total 48 live (16 ORDS + 1 `QSPARK_API` + 31 OIC), or 49 with the removed scripted
`qspark_json(VARCHAR2)` overload; functions total 11 (5 ORDS + 6 `QSPARK_API`). Handler existence
is verified; individual live execution is not. No DB change was made during the audit.

Verified 2026-11-30: `.\.venv\Scripts\python.exe -m pytest -q` → **212 passed in 189.17s**
(this change set touched docs and SQL scripts only; no Python source changed).
Not verified: logged-in browser rendering of the five analytics pages against the recompiled
procedures.

---

## Shared parking-ticket card (20 Nov 2026)

No pytest suite exists in this checkout, so verification used Jinja template parsing plus live
browser checks against the dev server (`:5000`), logged in as a real CUSTOMER against ORDS.

| Check | Result |
|---|---|
| `python -c "from jinja2 import ...; e.get_template(n) for n in base/booking/confirm/my_bookings"` | `templates parse OK` |
| `QSTicket.html(sample)` — all eight labels + values, no `undefined`, `.ticket` classes | PASS (browser eval, 0 console errors) |
| `QSTicket.download(...)` → `QSP-TEST-TICKET.png` | 93,620 bytes, completed, no console errors |
| My Bookings → Details (CONFIRMED `QSP-20261114-222957-85A8336F`) | card rendered, real QR, `Active`, "Scan at gate", download button |
| Download from that dialog → `QSP-20261114-222957-85A8336F.png` | 102,367 bytes, completed |
| My Bookings → Details (CANCELLED `QSP-20261113-221109-9DAE06F1`) | card rendered, `Cancelled` slate pill, "QR not available" placeholder, no QR |
| `/confirm/QSP-20261114-222957-85A8336F` | card rendered, real QR, `Active`, gate events, download button |
| Computed style of generated card vs landing `.ticket` | display/border-radius/box-shadow/max-width/background identical (only auto-sized column widths differ) |

### Details-dialog ticket proportions fix (same day)

Live browser check found the ticket rendering taller than wide in the My Bookings Details dialog:
the shared `.app-dialog` capped it at 430 px, so `.ticket` shrank to 375 px, its two value cells
wrapped, and the card measured 375×349. On viewports under 600 px the global `@media (max-width:
599px)` stacked the card into one column (271×496).

| Viewport | Before | After |
|---|---|---|
| 1232 px (user's Edge) | 375×349, wrapped values | **420×313**, `258.667px 160px` columns, all values single-line |
| 373 px (narrow pane) | 271×496, stacked | **302×270**, `220.667px 80px` columns, all values single-line |

Fix: `#detailDialog` gets `max-width:480px`; under 600 px a dialog-scoped override keeps the
landscape layout with a compact QR panel instead of the landing page's stack. CONFIRMED still
shows the real QR; CANCELLED still shows `Cancelled` + "QR not available". No console errors.

Not verified: the booking.html success panel end to end — completing a real booking would debit
a live wallet, so it was checked by the shared-helper output and by the template/element wiring
instead. PNG rasterisation mirrors the CSS by hand; future `.ticket` style changes must update
`src/static/js/core/ticket.js` too. Material Symbols cannot be rasterised onto canvas, so the
downloaded status pill uses a drawn check glyph.

### Ticket UX polish (same day)

| Check | Result |
|---|---|
| Landing sample ticket: 8 labels incl. `Date`, `Booked slot`, `Valid until 11:30 AM`, single ref + copy icon, QR enlarge | PASS (browser eval, 0 console errors) |
| My Bookings details CONFIRMED at 1232 px | card 420×360, QR 140px, values single-line, `Valid until 2:00 PM`, `Tap to enlarge`, download `btn-primary`, Close `btn-secondary` |
| Same dialog at 373 px | card 302×289, QR 74px, no value wrapping (scrollWidth == width) |
| CANCELLED booking | "QR not available" placeholder, no `Valid until`, ref + copy icon |
| QR tap → `#qrFullscreen` dialog | opens with real base64 QR / landing image, correct ref; close works |
| Copy ref button | toast "Reference copied." |
| `QSTicket.download` PNG | `QSP-UX-CHECK.png`, 110,308 bytes, completed, 0 console errors |
| Jinja parse (base, landing, booking, confirm, my_bookings) | PASS |

Not verified: automatic screen-brightness boost (no browser API); actual gate scanner readability of the enlarged QR. At the time of that check no automated suite existed in this checkout; suites were added later (see 30 Nov 2026 frontend-audit section).

## OIC INT07 multiverb endpoint (23 Nov 2026, manual Postman + SQL Developer)

No pytest suite was run for OIC work; the integration is external to Flask. All calls were made by the user in Postman against the activated `QSPARK_ADMIN_USERS_V1` endpoint with OIC Basic auth and header `X-QSPARK-Actor-Id: 1`. Activated base and operation contracts are recorded in `documents/markdown/api.md`.

| Check | Result |
|---|---|
| `POST /admin/users` body `{full_name:"Test User",email:"testuser1@example.com",...,username:"testuser1",password_hash:"samplehash"}` | HTTP 200, `{"data":"{\"user_id\":54,\"username\":\"testuser1\",\"message\":\"Customer created\"}"}`; SQL Developer: user 54 = `CUSTOMER`/`PENDING`/wallet 1000 |
| `PUT /admin/users/54` (name/phone/status ACTIVE) | HTTP 200 with `{"data":...}`; `UPDATE_USER` audit rows 68–70 present |
| `POST /admin/users/54/wallet-adjustments` body `{"amount":2000,"description":"Admin adjustment"}` | HTTP 200 with `{"data":...}` after response-mapper fix; ledger row `TXN-20261123-043911404888-60EB2CDA`, `ADMIN_ADJUSTMENT`/`CREDIT` 2000, balance 1000 → 3000; audit row 71 `1000 → 3000`, `created_by = 1` |
| `DELETE /admin/users/54` (no body) | HTTP 200, `{"data":"{\"message\":\"User deleted\"}"}`; row retained with `account_status='DELETED'`, `updated_by=1`; audit rows 72/73 `CUSTOMER → DELETED` |
| Second DELETE test on fresh user | HTTP 200, `{"data":"{\"message\":\"User deleted\"}"}`; audit row 75 `CUSTOMER → DELETED`, `created_by = 1` |
| OIC mapper validation | `Map to admin_user_wallet_adjust successfully validated` after removing the stale hand-pasted `nstrgmpr:data` node; the generated `ns26:response-wrapper/ns26:data` mapping from `P_JSON` is valid |

Earlier blank HTTP 200 on the wallet call was traced to an empty response mapper (`<nstrgmpr:executeResponse/>`). It returned no body even though the wrapper ran. The trigger request mappers and `QSPARK_OIC_WRITE` package were correct; no wrapper SQL was changed for this fix.

## OIC INT06 auth endpoint (23 Nov 2026, manual OIC Test console)

No pytest suite was run; this integration is external to Flask. All calls were made in the OIC Test console with OIC Basic auth and the internal token header. Activated base and operation contracts are recorded in `documents/markdown/api.md`.

| Check | Result |
|---|---|
| `POST /auth/login` body `{"username":"pawan.simha","password":"dummy"}`, header `X-QSPARK-Internal-Token` | `{"data":"{\"user_id\":1,\"admin_id\":\"QSSA01\",\"full_name\":\"Pawan Simha R\",...,\"role\":\"SUPER_ADMIN\",\"wallet_balance\":20205,\"account_status\":\"ACTIVE\"}"}` — full user, no `password_hash` |
| `PATCH /auth/me`, headers actor `1` + token + content-type, no-op body (current user-1 values) | `{"data":"{...full user object...}"}` with unchanged values; no DB change |
| Bad/missing token in OIC Test console | `{"data":"{\"code\":403,\"error\":\"Forbidden\"}"}` — wrapper gate, HTTP 200 |
| `Map login` empty (`<nstrgmpr:executeResponse/>`) | Fixed by enabling `P_JSON` on the `sp_login` Invoke output and mapping `P_JSON → Data` in Designer |
| `PATCH /auth/me` returned 404 `Resource[/auth/me] not found` | Activated OpenAPI showed `"/auth/me " : { "patch" : ... }` — trailing space in the trigger resource path. Removed, re-activated, re-tested successfully |

Not verified: Flask `WRITE_BACKEND=OIC` switch (not implemented); OIC OAuth2 auth path (only Basic auth tested); password verification (the wrapper does not check passwords — Flask does); INT05 and INT04.

## OIC INT03 booking writes endpoint (23 Nov 2026, manual Postman + SQL Developer)

No pytest suite was run; this integration is external to Flask. All calls were made by the user in Postman against the activated `QSPARK_BOOKING_WRITES_V1` endpoint with OIC Basic auth and header `X-QSPARK-Actor-Id: 1`. Activated base and operation contracts are recorded in `documents/markdown/api.md`.

| Check | Result |
|---|---|
| OIC Test console, `POST /bookings/hold` body `{slot_id:11,vehicle_number:"MH 12 A 1234",vehicle_format:"std1",booked_from:"2026-11-24T06:00:00",booked_until:"2026-11-24T08:00:00"}` | HTTP 200, `HELD`, ref `QSP-20261123-104415078292-60F0466A`; activity stream showed Trigger Pick → Map → Invoke → Map → Reply |
| Postman repeat of the same hold | Business 409 inside `data`: `Slot already has an overlapping booking` |
| Postman hold with reused vehicle, different date | Business 409: `Vehicle already has an active booking` |
| Postman hold, fresh vehicle/date | `HELD`, ref `QSP-20261123-105119160386-60F05FB1`; SQL Developer confirmed row in `NOV_2026_BATCH.QSPARK_BOOKINGS` with `booking_status='HELD'` |
| `POST /bookings/{ref}/confirm` with body `{}` + `Content-Type` | 415 `Unsupported Media Type` — endpoint has no request payload; must send no body and no `Content-Type` |
| Confirm with no body, no `Content-Type`, lowercase `ref` XPath not yet fixed | 404 `Booking not found`; `p_path.ref` was empty because the source element is lowercase `ref` |
| Confirm after `local-name()='ref' or local-name()='Ref'` fix + response-map fix | `CONFIRMED`, `amount_debited:10`, `new_wallet_balance:20195`, `qr_generated:true` |
| `POST /qr/scan` twice with `scan_method:"QR"` | First `ENTRY` (`entry_time` present), second `EXIT` (`exit_time`, `overstay_hours:0`, `overstay_amount:0`) |
| `POST /admin/qr/scan` on already-exited booking | Business 409: `Vehicle already exited` — correct validation |
| `POST /admin/qr/scan` on fresh confirmed booking `QSP-20261124-064530329834-61010E6F`, `scan_method:"MANUAL"` (24 Nov 2026) | HTTP 200, `data` = `{"action":"ENTRY","booking_reference":"QSP-20261124-064530329834-61010E6F","user_name":"Pawan Simha R","vehicle_number":"MH 12 Y 8888","slot_number":"B1-16","entry_time":"2026-11-24T09:04:41","message":"Entry granted"}` |
| Fresh hold → `POST /bookings/{ref}/cancel` with no body/no `Content-Type` | First attempt 404 (same `Ref` casing bug); after fix `CANCELLED`, `refund_amount:0`, `penalty_amount:0`, `new_wallet_balance:20205` |

Build fixes recorded during this session: (1) `p_path` for confirm/cancel changed from `local-name()='Ref'` to `local-name()='ref' or local-name()='Ref'`; (2) the confirm and cancel response Maps were unconfigured and were filled with `OutputParameters/P_JSON → Response Wrapper/Data`; (3) request mappers use `local-name()` XPaths so no undeclared namespace prefixes are needed; (4) `xsi:nil="false"` is required when the mapper emits a nillable `response-wrapper` (an empty `xsi:nil=""` fails validation).

Not verified: Flask `WRITE_BACKEND=OIC` switch (not implemented); INT05, INT04.

## OIC INT01 booking orchestration endpoint (24 Nov 2026, manual Postman)

No pytest suite was run; this integration is external to Flask. The call was made by the user in Postman against the activated `QSPARK_BOOKING_FLOW_V1` endpoint with OIC Basic auth and `X-QSPARK-Actor-Id: 1`. The activated endpoint prefix is the integration name, not the trigger name `book_slot`:

```
POST https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_BOOKING_FLOW_V1/1.0/bookings/orchestrate
```

| Test | Result |
|---|---|
| Postman POST with `{slot_id:12,user_id:1,actor_id:1,vehicle_number:"MH 12 A 5678",vehicle_format:"std1",booked_from:"2026-11-27T06:00:00",booked_until:"2026-11-27T08:00:00"}` | HTTP 200, `message` = `{"booking_reference":"QSP-20261124-053810433007-61001DA3","booking_status":"CONFIRMED","amount_debited":10,"new_wallet_balance":20195,"qr_generated":true,"message":"Booking confirmed. QR generated."}` |
| Postman POST after adding all fault handlers and reactivating, fresh vehicle `MH 12 Y 8888`, slot 16, 2026-12-04 06:00–08:00 | HTTP 200, `message` = `{"booking_reference":"QSP-20261124-064530329834-61010E6F","booking_status":"CONFIRMED","amount_debited":10,"new_wallet_balance":20195,"qr_generated":true,"message":"Booking confirmed. QR generated."}` |
| Postman POST with reused vehicle `MH 12 A 5678` (debug) | HTTP 200 with **blank body**; child hold returned `{"data":"{\"code\":409,\"error\":\"Vehicle already has an active booking\"}"}`, confirm map got empty `ref`, confirm Invoke faulted, `book` fault handler ran. Root cause is test data, not the maps (hold request and confirm request XSLT both inspected and correct). |

| Re-run reused-vehicle fault after adding error-reply Map `book_slot` in `book` fault handler | HTTP 200 with body `{"code":406,"step":"book","message":"<![CDATA[CASDK-0041: ...406 Not Acceptable...]]>"}` — no longer blank. `code` comes from `$bookFaultObject/fault/errorCode`, `step` is literal `book`, `message` from `fault/reason`. Target schema has no `Error` field, so `message` carries the reason; the CDATA wrapper is OIC's. |

Not verified: Flask `WRITE_BACKEND=OIC` switch; INT05, INT04. INT01 is Active in OIC; both scope fault handlers have error-reply maps.

## Common Error Handler wiring — verified in INT01 (24 Nov 2026)

The org-provided `COMMON_ERROR_HANDLER` V1.0.1 in project `INTEGRATION_CEH` is documented in `documents/markdown/api.md` and `VERSION 3.0/OIC-INTEGRATION-MAP.md`. All three INT01 handlers (`get`, `book`, global) contain a Map + Invoke to it. The original maps used `$bookFaultObject/fault/errorCode` (or no `TemplateParameters` in global) for the `{app-name}` path parameter, causing faults to log under app `406` (row 86). Fixed by forcing literal `app-name = 'QSPARK'` in all three maps; global also needed `ns28` namespace + `TemplateParameters`.

Evidence: direct probe `POST .../INTEGRATION_CEH/.../1.0/ceh/QSPARK` → `{"status":"SUCCESS","message":"Error logged"}`, row 87 `QSPARK | ERR-QSPARK-PROBE`. Re-run of the reused-vehicle fault after reactivation → row 88 `QSPARK | 406 | CASDK-0041...`. `QSPARK` is the correct registered app name.

Row 128 from the forced fault: `APPLICATION_NAME = QSPARK`, `ERROR_CODE = 406`, matching CDATA message, `CREATED_BY = 1`, `INSTANCE_ID = 1`, `CREATION_DATE = 25-NOV-26 12.17.02 PM`. After mapping `Instance ID` from `Integration Metadata → Runtime Details`, rows 130/131 (`QSPARK | 406`) carry real ids `yUht7OjOEfGnauXizVD_8w` and `2Vyjx-jOEfGSG7t0hlSRHQ`, resolving Q9. Both new rows have blank `CREATED_BY`, so the `user` mapping still needs correction in all three INT01 CEH maps. CEH handlers on INT02/03/04/05/06/07/08 are intentionally unwired by user decision (2026-11-25); wire only if requested.

Re-verified 25 Nov 2026 after the CEH owner registered the recipient for App Name `QSPARK`: the same reused-vehicle orchestration fault returned `{"code":406,"step":"book","message":"<![CDATA[CASDK-0041…]]>"}` and delivered an email to `pawan.simha@conneqtiongroup.com` with the same code and message. The log query `select error_id, app_name, error_code, error_message, created_at from common_error_log` failed with `ORA-00904: CREATED_AT invalid identifier`; use `select * from common_error_log order by error_id desc fetch first 5 rows only;` instead.

## OIC INT08 super-admin admins endpoint (25 Nov 2026, manual Postman)

No pytest suite was run; this integration is external to Flask. The user called the activated `QSPARK_SUPER_ADMIN_ADMINS_V1` endpoint in Postman with OIC Basic auth and `X-QSPARK-Actor-Id: 1`. Base:

```
https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_SUPER_ADMIN_ADMINS_V1/1.0
```

| Test | Result |
|---|---|
| `POST /super-admin/admins` with `full_name`, `email`, `phone`, `gender`, `company_name`, `username`, `password_hash` | HTTP 200, `data` = `{"user_id":56,"admin_id":"ADM261125035837826","message":"Admin created"}` |
| `PUT /super-admin/admins/56` with `full_name`, `phone` | HTTP 200, `data` = `{"message":"Admin updated"}` |
| `PATCH /super-admin/admins/56/status` with `{"account_status":"SUSPENDED"}` | Reported working after the payload-map fix; exact success body was not pasted into the chat |
| `DELETE /super-admin/admins/4` | HTTP 200, `data` = `{"message":"Admin deleted"}`; soft delete |
| `DELETE /super-admin/admins/7` where the row is `SUPER_ADMIN` | HTTP 200, `data` = `{"code":403,"error":"Only ADMIN accounts can be deleted"}` |

Build fixes recorded during this session: (1) `X-QSPARK-Actor-Id` was declared on `super_admin_update` only, so OIC dropped it on the other three operations and wrappers returned 401; added it to all four; (2) editing the trigger reset `Map to sp_super_admin_create` to `Map (Unconfigured)`, leaving only `P_ACTOR_ID`, which produced 400 `full_name, phone, username and password_hash are required`; rebuilt all four input parameters; (3) `P_PAYLOAD` in the create map needed `local-name()` matches with capitalised alternatives for the generated request elements; (4) the status map had no `account_status`, so `NULL` passed the `NOT IN` check and the update raised `ORA-01407`; mapped `account_status`; (5) all four response maps map `OutputParameters/P_JSON → data`.

Not verified: Flask `WRITE_BACKEND=OIC` switch. CEH on INT02–INT08 is intentionally out of scope (user decision 2026-11-25).

## OIC INT05 admin config endpoint (25 Nov 2026, manual OIC Test + Postman)

No pytest suite was run; this integration is external to Flask. The user called both the OIC Test console and the activated endpoint with OIC Basic auth and `X-QSPARK-Actor-Id: 1`. Base:

```
https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_ADMIN_CONFIG_V1/1.0
```

| Check | Result |
|---|---|
| `POST /admin/cancellation-rules` with `rule_code:"OICTEST001"` | `{"data":"{\"rule_id\":24,\"message\":\"Rule created\"}"}` |
| Same code reused | Business ORA-00001 on `UQ_QSPARK_CANCELLATION_RULES_CODE` inside `data` — correct validation |
| Fresh `rule_code:"OICTEST002"` | `{"data":"{\"rule_id\":27,\"message\":\"Rule created\"}"}` |
| `PUT /admin/cancellation-rules/27` with `refund_percent:80`, `penalty_percent:20` | Reported working after map fix; exact body not pasted into the chat |
| `DELETE /admin/cancellation-rules/27` | `{"data":"{\"message\":\"Rule deactivated\"}"}` in both OIC Test and Postman |
| `PUT /admin/master/slots/46/status` body `{"control_status":"ADMIN_RESERVED"}` | `{"data":"{\"slot_id\":46,\"control_status\":\"ADMIN_RESERVED\"}"}` in both |
| `PATCH /admin/slots/46/control-status` body `{"control_status":"ACTIVE"}` | `{"data":"{\"slot_id\":46,\"control_status\":\"ACTIVE\"}"}` in both |
| `PUT /admin/master/floors/1` body `{"floor_status":"CLOSED"}`, then `OPEN` | `{"data":"{\"message\":\"Floor updated\"}"}` in both; floor restored to `OPEN` |

Build fixes recorded during this session: (1) path template params are `slot_id`/`floor_id`/`rule_id`, not `{id}`; (2) each operation's custom-header namespace prefix differs (`ns24`, `ns22`, `ns26`, …) and must be generated in Designer — copying another operation's prefix validates but sends NULL and returns 401; (3) OIC's sample has two actor-id header nodes, so the scalar XPath needs `[1]`; (4) calling Execute with an empty Test Source also throws `XPath expression failed to execute` — **Generate inputs** first; (5) duplicate target elements and an Invoke without a selected procedure must be fixed before activation.

## OIC INT04 super-admin infra endpoint (25 Nov 2026, manual OIC Test + Postman — complete)

All 10 operations and 10 invoke/response map pairs are built, activated and verified. Base:

```
https://conneqtion-dev2-bmwxqal1yvum-bo.integration.ap-mumbai-1.ocp.oraclecloud.com/ic/api/integration/v2/flows/rest/project/QSPARK_MANAGEMENT_SYSTEM/QSPARK_SUPER_ADMIN_INFRA_V1/1.0
```

| Check | Result |
|---|---|
| `POST /super-admin/users/56/wallet-adjustments` body `{"amount":10,"description":"OIC test adjustment"}` (OIC Test) | `{"data":"{\"user_id\":56,\"adjustment\":10,\"previous_balance\":1000,\"new_balance\":1010}"}` |
| Same call in Postman | `{"data":"{\"user_id\":56,\"adjustment\":10,\"previous_balance\":1010,\"new_balance\":1020}"}` — later reversed by `{"amount":-20}`, balance restored to 1000 |
| `POST /super-admin/floors` body `{"floor_code":"OICF1"}` | `{"data":"{\"floor_id\":9,\"floor_code\":\"OICF1\"}"}` |
| `POST /super-admin/floors` body `{"floor_code":"OICF2"}` | `{"data":"{\"floor_id\":10,\"floor_code\":\"OICF2\"}"}` |
| `PUT /super-admin/floors/1` body `{"floor_status":"CLOSED"}` | `{"data":"{\"message\":\"Floor updated\"}"}` in both; restored to `OPEN` |
| `DELETE /super-admin/floors/10` | `{"data":"{\"message\":\"Floor deactivated\"}"}` in both; soft delete |

| `POST /super-admin/floors/9/slots` body `{"slot_number":"OIC1","vehicle_type_id":1}` | OIC `{"data":"{\"slot_id\":258,\"slot_number\":\"OIC1\"}"}`; Postman repeat → business 409 `Slot number already exists on this floor` |
| `PUT /super-admin/slots/258` body `{"control_status":"MAINTENANCE"}` | Postman first returned HTTP 405 because the trigger operation was saved with the wrong verb; after correcting it to `PUT` and re-activating, both OIC Test and Postman returned `{"data":"{\"message\":\"Slot updated\"}"}`. Restored to `ACTIVE` |
| `DELETE /super-admin/slots/258` | `{"data":"{\"message\":\"Slot deactivated\"}"}` in both; soft delete |
| `POST /super-admin/bookings/QSP-20261124-053810433007-61001DA3/cancel` | OIC `{"data":"{\"booking_reference\":\"…\",\"booking_status\":\"CANCELLED\",\"refund_amount\":10}"}`; Postman repeat → business 409 `Only HELD or CONFIRMED bookings can be cancelled` |
| `PATCH /system/super-admin/session` body `{"idle_timeout_minutes":15}` | `{"data":"{\"idle_timeout_minutes\":15}"}` in both; original setting was not recorded |
| `PATCH /system/super-admin/system/status` body `{"system_status":"OFFLINE"}`, then `ONLINE` | `{"data":"{\"system_status\":\"OFFLINE\"}"}` in both, restored to `ONLINE` |

Build rule confirmed: tick *Add and review parameters* only when the URI contains `{param}`; no-body operations omit *Configure a request payload*. The repeatable pattern is documented in `VERSION 3.0/OIC details/11-verified-build-pattern.md`.

Not verified: Flask `WRITE_BACKEND=OIC` switch. CEH on INT02–INT08 is intentionally out of scope (user decision 2026-11-25). OIC build phase is complete: 8 integrations, 33 operations, all activated and verified.

## Runtime write-backend cutover — Flask tests (26 Nov 2026)

All commands were run from the repository root in the active `.venv`. HTTP was replaced by the recording fake in `tests/conftest.py`; no live OIC call was made.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_write_backend_switch.py -q` | `8 passed in 0.52s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_oic_client.py -q` | `72 passed in 0.27s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_super_admin_guard.py -q` | `21 passed in 0.54s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_confirmation_gate.py -q` | `17 passed in 1.60s` |
| `.\.venv\Scripts\python.exe -m pytest -q` | `118 passed in 2.75s` |

Not verified in this run: live OAuth against IAM, live Flask→OIC writes, Playwright/a11y/browser suites (they were not run).

### `oracle/11_write_backend_setting.sql` re-run (26 Nov 2026)

Run by the user in SQL Developer as the schema owning `qsparking.api.v3`. Actual output:

```text
0 rows inserted.


PL/SQL procedure successfully completed.


PL/SQL procedure successfully completed.


PL/SQL procedure successfully completed.


Commit complete.

WRITE_BACKEND seed, template and handlers created.
```

Result: clean. `0 rows inserted` is expected because the `WRITE_BACKEND` seed row already existed from the first run; the template and both handlers were replaced in place with the service-read version. This run happened before the header-transport update, so it does not prove the current SQL file is deployed.

## Step-up transport fixes verification (26 Nov 2026, review rerun)

Fresh commands run after the three fixes and the document edits. Bytecode and pytest cache writes were disabled.

| Command | Result |
|---|---|
| `$env:PYTHONDONTWRITEBYTECODE='1'; .\.venv\Scripts\python.exe -m pytest tests/test_confirmation_gate.py tests/test_write_backend_switch.py tests/test_oic_client.py tests/test_super_admin_guard.py tests/test_step_up_dialog.py -q -p no:cacheprovider` | `121 passed in 3.19s` |
| `$env:PYTHONDONTWRITEBYTECODE='1'; .\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | `121 passed in 3.10s` |
| `$env:PYTHONDONTWRITEBYTECODE='1'; .\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | `121 passed in 2.91s` (final run after all document edits) |

Code state at this run:

- `PATCH /api/system/super-admin/system/status` forwards only `system_status`; `confirm_word` and `password` are stripped before the ORDS call.
- The backend selector read sends `X-QSPARK-Internal-Token` in the header; the token is absent from the query string.
- The step-up dialog Confirm button is `type="submit"` and the form `submit` listener calls `preventDefault()` before validation. `tests/test_step_up_dialog.py` is a static source check, not a browser keyboard test.

The user re-ran `oracle/11_write_backend_setting.sql` after the header-transport update. Actual SQL Developer output:

```text
0 rows inserted.
PL/SQL procedure successfully completed.
PL/SQL procedure successfully completed.
PL/SQL procedure successfully completed.
Commit complete.
WRITE_BACKEND seed, template and handlers created.
```

Result: clean. The template and both handlers were replaced in place with the header-reading GET handler.

Post-deploy check: the header GET first returned `401 Authentication required`. The actor fallback (`?actor_user_id=1`) returned `200 {"write_backend":"ORDS"}`. A local SQL comparison returned `DIFFERENT`, so the `.env` token did not match the `QSPARK_INTERNAL_TOKEN` row in Oracle. The user updated that row and committed. The final header retry still returned `401`. A repeat of the local SQL comparison returned `DIFFERENT` again, so the Oracle row still does not equal the raw `.env` token. The Postman `Tests` JavaScript was accidentally pasted into SQL Developer and produced harmless `Unknown Command` errors; it belongs in the Postman Tests tab. Fingerprint comparison (length + SHA-256 prefix) confirmed the mismatch without exposing the token: `.env` = `LEN=43 SHA=46fc2972b1e37bcc`, Oracle row = `LEN=44 SHA=BEAEB6227D46CA85`. Earlier PowerShell attempt failed only because the lines were pasted into Command Prompt/SQL Developer; the Python one-liner ran correctly. Root cause found and fixed: the Oracle row held a token one character longer than `.env`. After the row update, its fingerprint matched `.env` exactly (`LEN=43 SHA=46FC2972B1E37BCC`). The header GET still returned `401`. Postman Console then confirmed the outgoing header name is exact, the value is 43 characters, and it has no `{{`, no `Bearer`, and no quotes or spaces. So the header is being sent correctly and the database row is correct. The next hypothesis is that the deployed ORDS GET handler is still the older query-parameter version despite the clean script output. `ORDS_METADATA.ORDS_HANDLERS` returned `ORA-00942` for the user's schema. The query-param fallback then returned `401` even with the corrected token, which rules out the old query-param handler and confirms the header version is the one being called. `USER_ORDS_HANDLERS` exists but has no `PATTERN` or `MODULE_NAME` column. `DESC` showed `ID`, `TEMPLATE_ID`, `METHOD`, `SOURCE` (CLOB) and related columns. A `DBMS_LOB.INSTR` query on `SOURCE` is being used to identify the deployed handler kind without printing the source. The raw token was pasted into chat during debugging; it should be rotated after this session. A temporary debug handler was deployed to inspect the ORDS-side value; its Postman call returned `403`, which is inconclusive. External review correctly noted that `qspark_json`/`qspark_err` must not be executed directly in SQL Developer because they need an OWA request context; it incorrectly assumed the debug block was run that way instead of through `ORDS.DEFINE_HANDLER`. The handler must be restored with `11.sql`, then Test A (`?actor_user_id=1`) and Test B (header) re-run.

Still pending: successful header GET, one live Flask-to-OIC write with IAM OAuth accepted, browser and accessibility suites if restored, and a commit.

## Header binding change (26 Nov 2026)

After restoring `11.sql`, actor fallback still returned `200 {"write_backend":"ORDS"}` and the header GET still returned `401`. All simpler causes were ruled out: correct URL, correct template, correct Super Admin, correct DB token fingerprint, correct Postman header, and the header-version handler deployed. The remaining suspect is OWA CGI variable naming in this ORDS environment.

Changed `oracle/11_write_backend_setting.sql` to bind the header with `ORDS.DEFINE_PARAMETER` and use `:internal_token` in the GET handler instead of `owa_util.get_cgi_env('HTTP_X_QSPARK_INTERNAL_TOKEN')`.

| Command | Result |
|---|---|
| `$env:PYTHONDONTWRITEBYTECODE='1'; .\.venv\Scripts\python.exe -m pytest tests/test_write_backend_switch.py -q -p no:cacheprovider` | `9 passed in 0.66s` |
| `$env:PYTHONDONTWRITEBYTECODE='1'; .\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | `122 passed in 2.71s` |

The user re-ran `oracle/11_write_backend_setting.sql` and then the header GET returned `200 {"write_backend":"ORDS"}`. The ORDS-side header binding fix is confirmed. Live IAM/OIC checks, browser/a11y suites and commit remain pending. IAM token request with OAuth client credentials in the form body returned `401 Unauthorized`. Basic client auth with `scope` returned `400 {"error":"invalid_request","error_description":"The request contains invalid parameters or values."}`. Basic without `scope` also returned `400 invalid_request`, so Basic auth is not accepted by this IAM token endpoint. The body-credential flow with `scope` removed also returned `400 invalid_request`. Postman Authorization tab state, variable resolution and the resolved token URL shape were checked next. A local key-only scan of `.env` showed it currently contains only `APP_ENV`, `SECRET_KEY`, `DATABASE_PATH`, `DB_BACKEND`, `SESSION_TIMEOUT`, `ORDS_BASE_URL` and `QSPARK_INTERNAL_TOKEN` — no `OIC_*` variables. The OIC values were entered only as Postman collection variables, so they must be checked there and then copied into `.env` before Flask can use OIC mode. All token-request variants still return `400 invalid_request`. Because `invalid_request` points at a bad parameter rather than bad credentials, the exact token URL and scope value were inspected. The user then added all `OIC_*` keys to `.env`. A key-only verification showed `OIC_TOKEN_URL` host `idcs-93fd80a1c03b4f2fab20827c96a67091.identity.oraclecloud.com` with path `/oauth2/v1/token`, `OIC_BASE_URL` as the OIC instance host, and credential lengths `id_len=32 secret_len=36 scope_len=118`. No secret values were recorded. The `OIC_SCOPE` is an IDCS-style scope: the OIC audience URL with `:443` followed by `urn:opc:resource:consumer::all`. Postman collection variables were updated, but the body-credential token request still returned `400 invalid_request`; the Basic-auth variant with the corrected values also returned `400 invalid_request`. `BODY_NO_SCOPE` with corrected values returned `400 invalid_request`. `BASIC_NO_SCOPE` also returned `400 invalid_request`. All four token-request variants now fail at IAM with `invalid_request`. A sanitized Postman Console capture of `BASIC_NO_SCOPE` confirmed the correct URL, `Content-Type: application/x-www-form-urlencoded`, an `Authorization: Basic ...` header, and body `grant_type=client_credentials` only. IAM still returned `400 {"error":"invalid_request","error_description":"The request contains invalid parameters or values."}`, so scope is required but the supplied scope has not been accepted. The capture also contained the reversible Basic credential header; the client secret must be rotated after this session.

### Root cause and resolution — short version

- **Symptom:** header GET `401`; actor fallback `?actor_user_id=1` `200`.
- **Secondary issue found and fixed:** `.env` token (43 chars) differed from the Oracle row (44 chars). After correction both fingerprints were `LEN=43 SHA=46FC2972B1E37BCC`. This alone did not fix the `401`.
- **Root cause:** the GET handler read the custom header with `owa_util.get_cgi_env('HTTP_X_QSPARK_INTERNAL_TOKEN')`; that CGI value was null in this ORDS environment, so the handler fell through to the actor check and rejected the request.
- **Fix:** `oracle/11_write_backend_setting.sql` now binds `X-QSPARK-Internal-Token` with `ORDS.DEFINE_PARAMETER` and the handler uses `:internal_token`.
- **Verified:** after re-run, header GET `200 {"write_backend":"ORDS"}`; focused suite `9 passed`, full suite `122 passed`.
- **Not caused by:** Postman variable, `Bearer` prefix, query token, old handler schema, or actor role. Full evidence is in `deployment.md`.

## IAM token endpoint diagnosis (26 Nov 2026)

All values below are statuses; no token or secret is recorded.

| Request | Result |
|---|---|
| Body credentials, with `scope` | `401 Unauthorized` |
| Basic auth, with `scope` (wrong Postman values at the time) | `400 invalid_request` |
| Basic auth, no `scope` | `400 invalid_request` |
| Body credentials, no `scope` | `400 invalid_request` |
| Basic auth, no `scope` (corrected `.env`/Postman values) | `400 invalid_request` |
| Body credentials, no `scope` (corrected values) | `400 invalid_request` |
| **Basic auth, with `scope` (corrected values)** | **`200`, `access_token` and `expires_in` present** |

Correction to the earlier note: the `400 invalid_request` on Basic without `scope` did not rule out Basic auth. `scope` is mandatory at this endpoint. The earlier no-scope tests were invalid probes, not evidence against Basic auth.

A sanitized Postman Console capture of `BASIC_NO_SCOPE` confirmed the correct URL `https://idcs-93fd80a1c03b4f2fab20827c96a67091.identity.oraclecloud.com/oauth2/v1/token`, `Content-Type: application/x-www-form-urlencoded`, an `Authorization: Basic …` header and body `grant_type=client_credentials` only. Adding `scope` to that same request returned `200`.

`.env` was checked by key only: `OIC_TOKEN_URL` host `idcs-93fd80a1c03b4f2fab20827c96a67091.identity.oraclecloud.com`, path `/oauth2/v1/token`; `OIC_BASE_URL` is the OIC instance host with no `/ic` suffix; `id_len=32 secret_len=36 scope_len=118`.

Code change: `src/services/oic.py` `_token()` now sends `auth=(OIC_CLIENT_ID, OIC_CLIENT_SECRET)` and a body of `grant_type=client_credentials` plus `scope`. `tests/conftest.py` records the `auth` keyword; `tests/test_oic_client.py` asserts the Basic tuple and exact body. The new test failed first (`auth=None`, `expected ('client-id','client-secret')`), then passed after the change.

Security: no secret values are stored in this repository; the access token is short-lived (`expires_in=3600`).

Real OIC trigger verified (26 Nov 2026): `PATCH .../QSPARK_AUTH_V1/1.0/auth/me` with `full_name="Pawan Simha R"` returned `200` with the expected `{"data":"<JSON string>"}` envelope; `user_id=1`, `role=SUPER_ADMIN`, name unchanged. Bearer auth in Postman's Authorization tab worked; the same value placed in the Headers tab failed, which is a Postman duplicate/disabled-header effect, not an application behavior. `src/services/oic.py` sets `Authorization: Bearer …` directly in each request header.

`.env` has no `WRITE_BACKEND` key, so the database selector controls routing and currently defaults to `ORDS`.

Still pending at that point: one live Flask-to-OIC write and browser/a11y suites. The write was later completed; see the current-state section.

The implementation was committed and pushed on 26 Nov 2026 as `b06d6a8` (`Add runtime OIC write backend with Super Admin step-up switch`). Full suite before commit: `123 passed in 9.47s`. No `.env` or `.db` file was staged. A follow-up doc-only commit `35e78a9` was also pushed.

## System-change audit viewer (26 Nov 2026)

The "Recent system changes" table on the Super Admin System page was a placeholder (`loadAudit()` wrote a static message; no API call). Added a read-only GET path; no OIC involvement.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_audit_log.py -q -p no:cacheprovider` | **3 passed** in 0.70s (test first failed 404/403 before implementation) |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | **126 passed** in 12.66s |

Files: `oracle/12_audit_log.sql` (new additive ORDS GET template/handler), `src/api/system.py` (`GET /api/system/super-admin/audit-log`, `SUPER_ADMIN` guard), `src/templates/super_admin_system.html` (`loadAudit()` now calls the API), `tests/test_audit_log.py` (new), `documents/markdown/api.md`. Tailwind rebuilt after the template change.

The ORDS script is a manual SQL Developer deploy by the user; the Flask route returns 503-style errors until it is run. The handler re-checks `SUPER_ADMIN` from `qspark_users.role`, so the `?actor_role=` query value cannot be spoofed.

Live verification after deploy: first handler version returned `HTTP 555 / ORDS-25001` (PL/SQL compile failure from inner `JSON_OBJECT(... RETURNING CLOB)` inside `JSON_ARRAYAGG`). Fixed by keeping `RETURNING CLOB` only on the outer aggregate, matching `08b`/`08e`; re-deployed and re-checked:
- Direct ORDS GET `?actor_user_id=1&actor_role=SUPER_ADMIN` → `200`, `items=14`, newest `WRITE_BACKEND_CHANGE` `ORDS→OIC` by `pawan.simha`.
- Flask test client with an injected SUPER_ADMIN session hitting `GET /api/system/super-admin/audit-log` → `200`, `items=14`. No password or token values were printed.

## Current state (26 Nov 2026) — supersedes older "pending" notes

This section is the authoritative status for this checkout. Older dated sections above are historical evidence; where they say "not implemented", "not verified" or "pending", the status below wins.

| Area | Status |
|---|---|
| Role/auth, CSRF, headers, production secret guard | Implemented; `tests/test_security.py` |
| Booking, wallet, QR, financial reconciliation | Implemented and tested; `tests/test_financial.py`, `tests/test_booking_safety.py`, `tests/test_qr_flow.py` |
| Oracle/ORDS datastore, 11 tables, ORDS module v3 | Implemented and deployed; `oracle/01`–`08e` scripts |
| Runtime `ORDS`/`OIC` write selector with Super Admin step-up | Implemented, deployed and verified; `oracle/11_write_backend_setting.sql` |
| IAM OAuth (`client_credentials`, Basic auth + scope) and direct OIC trigger | Verified live 26 Nov 2026; `src/services/oic.py` |
| Full Flask→OIC business write | Verified live 26 Nov 2026: no-op `PATCH /api/auth/me` through Flask returned `200` via OIC, zero ORDS PATCH calls; see below |
| System-change audit viewer | Implemented, deployed and verified live (14 rows); `oracle/12_audit_log.sql` |
| Browser/a11y suites | Not restored in this checkout; previously run in the 12 Nov environment as recorded above |

Latest full run after all code changes: `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` → **126 passed in 12.66s**. Focused audit run: `tests/test_audit_log.py` → **3 passed**. Pushed commits: `b06d6a8`, `35e78a9`, `08f00e5`, `011041d`, `782960f`.

## Live Flask→OIC write (26 Nov 2026)

Closed the last evidence gap with a no-op profile write through the real Flask route, real Oracle selector and real OIC trigger. No password, token or secret value was printed.

| Step | Result |
|---|---|
| Resolve selector inside the app context | `OIC` |
| ORDS read `api/auth/me` for actor 1 | `200`, `full_name = "Pawan Simha R"` |
| `PATCH /api/auth/me` with `{"full_name":"Pawan Simha R"}` from a Super Admin Flask session | `200`, no error |
| Instrumented `oic.call` | one call: `PATCH api/auth/me`, actor_id `1`, role `SUPER_ADMIN` |
| Instrumented `ords.requests.patch` | `0` calls — the write did not go to ORDS |
| ORDS read-back after the write | `200`, name unchanged |

The first attempt failed with `502 OIC request failed: InvalidHeader`. Root cause: `src/services/oic.py` put the integer actor id straight into `X-QSPARK-Actor-Id`; `requests` rejects non-string header values. Fixed by `str(actor_user_id)`. `tests/test_oic_client.py` now asserts the header is `"7"` and validates every header with `requests.utils.check_header_validity`; the test failed before the fix and passes after it.

Focused suite after the fix: `tests/test_oic_client.py` → **73 passed in 0.97s**. Full suite after the fix: `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` → **126 passed in 10.01s**.

## Browser and accessibility suites restored (26 Nov 2026)

The old Playwright suites in git history depended on a SQLite seed and `tests/live_server.py`, neither of which exists in the ORDS-backed app. Replaced with `tests/browser_support.py`, which runs the real Flask app on a loopback port with `requests` redirected to a fake ORDS transport. No real database, credentials or network call is involved.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_e2e.py -q -p no:cacheprovider` | **6 passed in 9.16s** |
| `.\.venv\Scripts\python.exe -m pytest tests/test_a11y.py -q -p no:cacheprovider` | **2 passed in 52.29s** (landing + 18 authenticated pages, zero axe violations) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider` | **3 passed in 115.58s** (Chromium, Firefox, WebKit) |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | **137 passed in 159.61s** |
| `.\.venv\Scripts\python.exe -m pytest tests/test_e2e.py tests/test_a11y.py tests/test_browsers.py -q -p no:cacheprovider` | **11 passed in 137.55s** (final browser rerun after fixture cleanup) |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | **137 passed in 120.10s** (final full rerun after fixture cleanup) |

Real defects found by the restored suites and fixed in the same change:

- axe `color-contrast`: `.sidebar-section` lost contrast through `opacity: 0.7`; removed the opacity. `#navWallet` and `.nav-ctrl-signout` used too-light foregrounds on tinted pills; changed to `#047857` and `#b91c1c`.
- axe `label`: the two wallet date filters had no accessible name; added `sr-only` labels tied with `for`/`id`, matching `typeFilter`.
- 320 px overflow: the topbar (title + wallet + clock + sign out) forced `scrollWidth=393` against a 320 px viewport in all three engines; below 600 px the live clock is hidden and topbar padding/gaps are reduced. Re-probe: `scrollWidth=320`, `clientWidth=320`.

The first e2e run also showed that the booking wizard's slot buttons live on step 3, not step 2; the test now completes the registration step before asserting on slots.

Reference value recovered from the live audit log: `SESSION_TIMEOUT_CHANGE 20 → 15` at `2026-11-25T11:13:21` by `pawan.simha`. The original idle timeout was **20 minutes**; the current stored value is **15 minutes**. The two later rows are no-op saves (`15 → 15`).

Session lifetime change (26 Nov 2026): `.env.example` now uses `SESSION_TIMEOUT=1800` (30 minutes), and `app.py` uses that value for both the idle check and the absolute page-session cap. `tests/test_session_lifetime.py` was written first and failed as expected (`1 failed, 1 passed`) because a 25-minute session was cleared by the old 20-minute cap. After the change it passed (`2 passed`). Full suite after the change: `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` → **139 passed in 117.47s**. The stored `SESSION_IDLE_TIMEOUT` row is still 15 minutes because Flask does not read it; restoring it to 20 remains a user decision.

## Super Admin floor PUT fallback (27 Nov 2026)

Live ORDS probes from this machine: raw `PUT .../qsparking/api/v3/api/super-admin/floors/1` returned `555 / ORDS-25001` for valid status, invalid status, empty body, missing actor and missing floor; Flask maps that to 502. The user repeated both raw requests in Postman: super-admin endpoint failed, `api/admin/master/floors/1` returned success. Patching the Flask route to call the master alias was written test-first: `tests/test_floor_update_fallback.py` failed with `{'code':200,'ok':True}` instead of the alias response, then passed after the one-line route change.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_floor_update_fallback.py -q -p no:cacheprovider` | first `1 failed`, then `1 passed in 0.20s` |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | `140 passed in 73.70s` |
| live probe through the Flask route against ATP ORDS | `PUT /api/super-admin/floors/1` → `200 {"message":"Floor updated"}`; `GET /api/slots/floors` reports floor 1 `OPEN` |

Not fixed at the time of that entry: the ORDS handler itself was still returning 555. OIC floor update reported success for nonexistent floor `999999` — a separate defect.

### ORDS-25001 root cause confirmed and SQL fix (27 Nov 2026)

The user changed only `qspark_audit(..., :body, ...)` to `qspark_audit(..., v_st, ...)` in the deployed floor PUT handler; the same Postman request then succeeded. Root cause: ORDS binds `:body` as CLOB and `qspark_audit.p_new` is `VARCHAR2`, so the anonymous block fails before its `BEGIN` logic. `tests/test_ords_audit_bind.py` was written first and failed (`2 failed`: six raw `:body` binds, zero conversions), then passed after all six audit calls in `oracle/08c_ords_writes.sql` were changed to `DBMS_LOB.SUBSTR(:body, 4000, 1)`.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_ords_audit_bind.py -q -p no:cacheprovider` | first `2 failed`, then `2 passed in 0.02s` |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | `142 passed in 75.09s` |

The corrected SQL has not been re-run in ATP by the assistant; the user's hand-edited floor handler is live and working. The OIC wrappers pass a CLOB local variable and were already working, so they were not changed.

Live confirmation by the user on 27 Nov 2026: after replacing only the audit argument with `v_st` in the deployed `api/super-admin/floors/:floor_id` PUT handler, the Postman request succeeded and a floor status update made through the application's infrastructure page also succeeded. The deployed handler still uses `v_st`; the repo script uses the equivalent generic `DBMS_LOB.SUBSTR(:body, 4000, 1)` form and has not been re-run in ATP. The Flask alias fallback in `/api/super-admin/floors/{id}` is still active, so that application test exercised the alias, not the repaired super-admin handler.

### Booking hold ORDS body bind (27 Nov 2026)

`/api/bookings/hold` returned 400 `slot_id, vehicle_number, booked_from, booked_until required` for every payload. Direct ORDS probes showed `api/super-admin/floors` POST and PUT read `JSON_VALUE(:body, ...)` correctly with the same body shape and length, and `api/auth/login` reads its body through `:body_text`. The OIC wrapper `sp_booking_hold` reads the identical payload from a local CLOB and returned 400 `invalid vehicle number format` for a bad plate, proving the validation logic is sound. Root cause: repeated `:body` binds in one ORDS PL/SQL block yield NULL for `JSON_VALUE`. Assigning `:body` directly to a CLOB variable produced ORDS-555; `v_body VARCHAR2(4000) := :body_text;` with every `JSON_VALUE` reading `v_body` fixed it. The user pasted that handler into ATP and the booking succeeded.

| Command | Result |
|---|---|
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_ords_hold_body_bind.py -q -p no:cacheprovider` | first `1 failed`, then `1 passed` |
| `.\\.venv\\Scripts\\python.exe -m pytest -q -p no:cacheprovider` | `143 passed in 75.03s` |

### Live booking + QR entry (27 Nov 2026)

User-reported result after the handler fix: booking `QSP-20261127-072104932009-613DE730` created for Pawan Simha R, vehicle `KA 90 A 5555`, slot `B1-12`; QR scan returned `Entry granted`, entry time `27 Nov 2026, 07:46 am`, slot status `OCCUPIED`. The input method (camera decoder vs manual reference) was not stated, so camera decoding is still unverified. The EXIT scan and overtime settlement have not been run in this check.

## Mobile navigation fix (27 Nov 2026)

User report: opening the forwarded 5000 port on a phone showed a desktop-looking page with no sidebar and no way to reach another page. Root cause: `app.css` hides `.sidebar` below 1024px and only `.sidebar.is-open` reveals it, but no element with `id="navToggle"` existed in any template; the script in `base.html` referenced a button that was never rendered. The viewport meta tag was already correct, so this was a missing navigation control, not a viewport-scale problem. `tests/test_browsers.py` previously checked only horizontal overflow, so a page with unreachable navigation passed CI.

Changes: `#navToggle` added to the topbar and `#sidebarClose` inside the drawer, with `#sidebarBackdrop`; open/close handlers wire button, backdrop, Escape and nav-link clicks, restore focus and set `.main-column.inert` while open. CSS adds safe-area insets, 44px touch targets, an ellipsis on the breadcrumb title, `.grid-pair` collapsing below 600px and wrapping of fixed-width card-header filters. Static guard `tests/test_mobile_nav.py`; browser test extended to 11 widths and drawer interactions.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_mobile_nav.py tests/test_browsers.py -q -p no:cacheprovider` | first `3 failed` (drawer transition not settled before position assertion), then `8 passed in 100.42s` |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | `148 passed in 176.92s` (includes `test_a11y.py`, `test_e2e.py`, `test_browsers.py`) |

Browser checks ran in Chromium, Firefox and WebKit at 320/360/390/414/600/768/820/1024/1280/1440/1920px with no page-level horizontal overflow and working drawer open/close. **WebKit is not Safari**; a physical iPhone Safari / Android Chrome run is still outstanding and cannot be done from this machine.

## Responsive shell redesign (27 Nov 2026)

User asked for a phone view that feels built for a phone and a laptop view that feels built for a laptop, with visible app branding and a sensible nav bar. The GitHub `responsive-layout-builder` skill was checked: its mobile-first/breakpoint/testing checklist is generic and matched the local guidance already in use; its React/Tailwind samples do not fit this Jinja shell. Design and plan are in `docs/superpowers/specs/2026-11-27-mobile-responsive-shell-design.md` and `docs/superpowers/plans/2026-11-27-mobile-responsive-shell.md`.

Changes: mobile topbar brand (logo + QSPARK), role-aware five-item bottom nav with **More** opening the existing drawer, drawer openers unified through `[data-nav-open]`, hidden breadcrumb below 600px to prevent 320px overflow, and `.table-wrap` tables stacked into labelled cards via `@container (max-width: 560px)` with labels injected from `<thead>` (including dynamically added rows). Desktop sidebar/collapse behaviour is unchanged. No Tailwind rebuild was needed.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_mobile_nav.py tests/test_browsers.py -q -p no:cacheprovider` | first `5 failed` (brand, tabs and CSS missing), then `12 passed in 139.63s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k stacked` | first `3 failed` (no `data-label`, no stacking), then `3 passed in 1697.80s` (machine was slow; full suite later ran in 223.56s) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_a11y.py -q -p no:cacheprovider` | `2 passed in 43.80s` |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | `155 passed in 223.56s` |

The stacked-table test injects a row into the real wallet table because the fake ORDS transport returns no transactions; it verifies the label observer and CSS, not production ledger data. WebKit here is not Safari, and no physical Android/iOS run was performed.

### Phone nav cleanup (27 Nov 2026)

User reported two phone-only problems: the topbar hamburger duplicated the bottom **More** button, and a sliver of the sidebar was visible before opening it. Root cause of the sliver: `.sidebar` sits at `left: calc(12px + env(safe-area-inset-left))`, so `translateX(-100%)` ended at x=12px and its 24px shadow extended further. Fix: translate the closed sidebar by `calc(-100% - 100px)`; hide `.nav-toggle` below 768px (tablets keep it); return focus to whichever opener was used instead of always the hidden hamburger. `tests/test_browsers.py` now asserts the closed sidebar's right edge is ≤0, the hamburger is hidden at 375px, focus returns to **More**, and the hamburger is still visible at 820px.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k "chromium and brand_and_bottom"` | first `1 failed` (sidebar right edge >0), then passed |
| `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k "brand_and_bottom or mobile_navigation"` | `6 passed in 78.73s` |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | `155 passed in 220.71s` |

### Step 4 dual-handle time slider (27 Nov 2026)

Replaced the start-time input and duration dropdown in `src/templates/booking.html` with two overlaid native range inputs and editable entry/exit time inputs. State flows through one sync function; the hold payload and server-side pricing are unchanged. `tests/test_booking_slider.py` was written first: its markup and CSS checks failed as expected, then passed after the change.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_booking_slider.py -q -p no:cacheprovider -k "markup or css"` | first `2 failed` (no slider markup or CSS), then passed |
| `.\.venv\Scripts\python.exe -m pytest tests/test_booking_slider.py -q -p no:cacheprovider` | `6 passed in 27.30s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_e2e.py tests/test_browsers.py -q -p no:cacheprovider` | `18 passed in 169.69s` |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | `161 passed in 229.20s` |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` (after the date-change clamp tweak) | `161 passed in 237.07s` |

The browser checks cover 30-minute snapping, keyboard arrow movement, a handle clamping instead of crossing, live duration and estimated amount, Review content, today's past-entry rejection and a 390 px viewport with no horizontal overflow. Most run in Chromium only; the entry-drag check runs in Chromium, Firefox and WebKit, and the touch-drag check uses Chromium touch emulation. The cross-engine suite still covers the rest of the wizard. WebKit here is not Safari, and no physical device run was performed.

**Entry handle frozen late in the day (27 Nov 2026):** at 23:30 the default was today with entry 22:30 and exit 23:00, both already past, so `earliestEntry()` clamped every left drag and the entry handle looked dead. `booking.html` now defaults to 09:00 tomorrow when the next half-hour is 23:00 or later, and re-picking today at that hour reverts to tomorrow with a warning. `tests/test_booking_slider.py` gained a fixed-clock regression test for both behaviours, a real mouse drag test across Chromium/Firefox/WebKit and a touch drag test.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_booking_slider.py -q -p no:cacheprovider -k late_evening` | first `1 failed` (date stayed today), then passed |
| `.\.venv\Scripts\python.exe -m pytest tests/test_booking_slider.py -q -p no:cacheprovider` | `11 passed in 55.90s` |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | `166 passed in 158.73s` |

### 15-minute steps and thumb alignment (28 Nov 2026)

User changed the confirmed interval from 30 to 15 minutes and reported that the thumbs sat slightly below the track line. `booking.html` now uses `step="900"` on both time inputs and `step="15"` on both range inputs, with `SLOT_MINUTES = 15`; ticks, snapping, minimum gap and validation follow the same constant. `app.css` moves `.time-range-input` up by 8px with `top: calc(2.4rem - 8px)` so each 24px thumb is centred on the 8px track in Chromium, Firefox and WebKit. `project-spec.md`, `frontend.md`, `open-questions.md` and the design/plan docs were updated to match.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_booking_slider.py -q -p no:cacheprovider` | `12 passed in 23.71s` |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | `167 passed in 134.65s` |

### Entry handle appears undraggable for today (28 Nov 2026)

At 15:07 the entry default was 15:15 (the next quarter-hour). Dragging the entry handle left was silently clamped to the next valid quarter-hour by `earliestEntry()`, so it looked frozen; the exit handle has no such clamp. Root cause was reproduced with a real Chromium/Firefox/WebKit mouse drag at a fixed clock. User chose to keep blocking past bookings and show feedback instead of allowing past times. `applyTimes()` in `booking.html` now emits one `warning` toast — "Entry time cannot be in the past for today." — per drag into the past, resetting on the next valid interaction. `tests/test_booking_slider.py` gained a fixed-clock regression test that first failed, then passed.

| Command | Result |
|---|---|
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_booking_slider.py -q -p no:cacheprovider -k entry_drag_into_past` | first `1 failed` (no toast), then passed |
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_booking_slider.py -q -p no:cacheprovider` | `13 passed in 56.83s` |
| `.\\.venv\\Scripts\\python.exe -m pytest -q -p no:cacheprovider` | `168 passed in 239.49s` |

## Unified vertical ticket JPG (28 Nov 2026)

Replaced the HTML/canvas ticket with one 760×1200 logical (1520×2400 px) vertical JPG rendered by Pillow in `src/services/ticket_image.py`. `GET /api/bookings/{ref}/ticket.jpg` reads the live ORDS booking, enforces owner/Admin+ access and streams the same bytes for on-screen display and `?download=1`. The QR uses the shared `src/services/qr_code.py` generator with the opaque reference as payload; non-confirmed bookings get a text placeholder instead of a fake QR. `src/api/qr.py` now uses that shared generator. The landing sample is a generated `ticket-sample.jpg`; the old `.ticket*` CSS, QR enlargement dialog, canvas exporter and `QR-LandingPage.webp` were removed.

`tests/test_ticket_jpg.py` was written first and failed with 12 missing-module/route failures; after implementation it passed. It checks fixed JPEG dimensions, deterministic bytes, real-data differences, long values across all five statuses, a QR that jsQR decodes back to the exact reference from the served JPG in Chromium, download headers, 401/403 guards, the HELD path, and that all templates use the single component.

| Command | Result |
|---|---|
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_ticket_jpg.py -q -p no:cacheprovider` (red) | `12 failed` |
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_ticket_jpg.py -q -p no:cacheprovider` (green, after adding long-value test) | `13 passed in 9.31s` |
| `.\\.venv\\Scripts\\python.exe -m pytest -q -p no:cacheprovider` | `181 passed in 302.92s` (includes `test_e2e.py`, `test_a11y.py`, `test_browsers.py`) |

The QR decode check ran in Playwright Chromium only; the JPG is browser-independent, but physical iOS Safari / Android Chrome download behaviour was not verified here. WebKit is not Safari.

## Premium compact ticket redesign (28 Nov 2026)

Rebuilt the ticket composition from scratch in `src/services/ticket_image.py`: 720×1120 logical / 2160×3360 pixel JPG, real `logo-dark.webp` in the navy header and `logo-light.webp` in the footer, variable Plus Jakarta Sans for true 400/500/600/700 weights, and tinted Google Material PNG icons for slot, vehicle, schedule, amount and reference. The slot/floor, vehicle, three-column date/entry/exit, payment band and QR sections are tighter; entry and exit always render 12-hour AM/PM through the shared `_time()` helper, and `QSTicket.alt()` uses the same format. The genuine QR remains 280×280 logical with a white quiet zone. Bundled font/icon licences live beside the assets.

`tests/test_ticket_jpg.py` was extended first and showed 5 expected red failures (AM/PM, noon/midnight, logo asset, Material icons, canvas size), plus a sixth JS alt-text assertion added before implementation.

| Command | Result |
|---|---|
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_ticket_jpg.py -q -p no:cacheprovider` (red) | `5 failed, 12 passed` |
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_ticket_jpg.py -q -p no:cacheprovider` (green) | `18 passed in 11.09s` |
| `.\\.venv\\Scripts\\python.exe -m pytest -q -p no:cacheprovider` | `186 passed in 296.61s (0:04:56)` |

Generated `src/static/images/ticket-sample.jpg` from the project's confirmed booking fixture: 2160×3360, 638,020 bytes, 22,364 header logo pixels, 5,531 footer logo pixels, 204,966 dark and 500,634 light QR pixels; the HELD variant has 0 dark pixels in the QR crop. Chromium/jsQR still decodes the served JPG's QR to the exact opaque reference. No OCR engine is installed here, so text was verified through the shared helpers and alt-text assertions rather than machine-read from the JPG; physical-device download behaviour remains unverified.

## Inter typography and Swiss-style ticket refinement (28 Nov 2026)

Refined the renderer again after reviewing the generated pass: 720×1080 logical / 2160×3240 pixel JPG, Inter variable font with real 400/500/600/700 weights, outlined Google Material icons, fewer rounded containers, hairline-separated rows, consistent 56/664 content edges, and vertically centred pill text. The real logo assets remain in header and footer. The QR stays 280×280 logical with genuine payload and quiet zone.

The review found a real bug: `_fit_text()` appended `…` even when a value already fitted. That is why ordinary values showed unnecessary ellipses. A regression test now checks that all sample values render without ellipsis.

| Command | Result |
|---|---|
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_ticket_jpg.py -q -p no:cacheprovider` (red) | `3 failed, 17 passed` |
| `.\\.venv\\Scripts\python.exe -m pytest tests/test_ticket_jpg.py -q -p no:cacheprovider` (green) | `20 passed in 10.71s` |
| `.\\.venv\\Scripts\\python.exe -m pytest -q -p no:cacheprovider` | `188 passed in 264.49s (0:04:24)` |

Regenerated `src/static/images/ticket-sample.jpg`: 2160×3240, 543,923 bytes, zero ellipsized text values during render, 5,922 header logo pixels, 4,439 footer logo pixels, 204,966 dark and 500,634 light QR pixels; HELD variant has 0 dark pixels in the QR crop. Chromium/jsQR still decodes the served QR to the exact opaque reference. Human-eye review of the JPG and physical-device download behaviour are still external to this environment.

## Final PNG ticket refinements (28 Nov 2026)

Applied the requested refinements without changing the Inter typography or overall composition: first row now reads amount → slot → floor and the old standalone amount row and isolated money icon are gone; the header logo grew from 38 to 52 logical pixels, "PARKING PASS" moved closer, and the Confirmed badge uses an 18 px green label in a taller pill; the QR grew from 280 to 312 logical pixels inside a subtle rounded white container; the reference heading, QR and full reference number are closer together. The renderer now outputs RGBA PNG with transparent rounded corners (2160×3000), the primary route is `/ticket.png` and `/ticket.jpg` is an alias returning the same bytes with `image/png`; the CSS frame was removed and the landing sample is `ticket-sample.png`.

The first focused run was red with 14 failures (PNG format, alpha, canvas size, larger QR/header, row order, routes and templates). A new assertion then caught a real remaining bug: `_fit_text()` still appended an ellipsis to values that fitted but whose ellipsis variant did not, so `F1-07` rendered as `F1-0…` in the narrower slot column. `_fit_text()` now returns a fitting value unchanged.

| Command | Result |
|---|---|
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_ticket_jpg.py -q -p no:cacheprovider` (red) | `14 failed, 11 passed` |
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_ticket_jpg.py -q -p no:cacheprovider` (second red, new ellipsis case) | `1 failed` |
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_ticket_jpg.py -q -p no:cacheprovider` (green) | `25 passed in 20.08s` |

Regenerated `src/static/images/ticket-sample.png`: 2160×3000 RGBA, 194,431 bytes, zero ellipsized values, 9,216 header logo pixels, 5,193 green badge pixels, 4,436 footer logo pixels, 256,760 dark and 619,336 light QR pixels; HELD variant has 0 dark pixels in the QR crop. Corner alpha is 0 and centre alpha is 255. Chromium/jsQR decodes the served PNG QR to `QSP-20261128-093012345678-ABCDEF12`. Human-eye review and physical-device download behaviour remain external to this environment.

## Newest-first ordering for all timestamped lists (29 Nov 2026)

`ords_response()` in `src/services/ords.py` now sorts every timestamped collection newest-first before `jsonify()`. A row's recency is the latest of `created_at`, `updated_at`, `entry_time`, `exit_time`, `scan_time` and `booked_from`; rows without a recognised timestamp keep their source order. This covers `/api/bookings/my`, `/api/admin/bookings`, booking `events[]` (scan history), wallet/ledger lists and audit rows, so every customer/Admin/Super Admin interface shows the latest booking or scan first.

`tests/test_list_ordering.py` was written first and failed for all four cases (booking list with a later scan, unsorted events, admin bookings, audit rows). The customer `items` payload has no scan timestamps in the ORDS read handler, so that list orders by booking time; Admin payloads include `entry_time`/`exit_time` and use them.

| Command | Result |
|---|---|
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_list_ordering.py -q -p no:cacheprovider` (red) | `4 failed in 2.24s` |
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_list_ordering.py -q -p no:cacheprovider` (green) | `4 passed in 0.77s` |
| `.\\.venv\\Scripts\\python.exe -m pytest -q -p no:cacheprovider` | `197 passed in 353.39s (0:05:53)` |

An earlier full-suite attempt was interrupted after a browser-test flake (`test_login_booking_and_responsive_layout[chromium]` failed once and the run stalled); that test passed in isolation and the fresh full run above was clean.

## Ticket primary-row and header alignment refinements (29 Nov 2026)

The first row now has two equal-sized primary values: the paid/estimated amount and one combined `FLOOR & SLOT` value using the slot number only. Both render at 44 px; the separate floor value is no longer drawn on the ticket. The vehicle number stays at 27 px. In the navy header, the left logo and right status pill are vertically centred in the dark band (visual centre 90 logical px); `PARKING PASS` moved below the logo so it does not overlap.

Three tests were added before the renderer change: merged label with no floor value, equal/larger primary sizes, and pixel-measured header centring. All three failed as expected (logo centre 59.33, badge centre 65.33), then passed after the renderer edit.

| Command | Result |
|---|---|
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_ticket_jpg.py -q -p no:cacheprovider` (red) | `3 failed, 24 passed in 13.87s` |
| `.\\.venv\\Scripts\\python.exe -m pytest tests/test_ticket_jpg.py -q -p no:cacheprovider` (green) | `27 passed in 5.26s` |
| `.\\.venv\\Scripts\\python.exe -m pytest -q -p no:cacheprovider` | `199 passed in 141.71s (0:02:21)` |

Regenerated `src/static/images/ticket-sample.png`: 2160×3000 RGBA, 194,650 bytes. Header red-pixel centre is 90.33 logical px and green-pixel centre is 90.33 logical px; QR placement and payload were not changed. Human-eye review and physical-device download behaviour remain external to this environment.

## Admin Configuration layout fix (30 Nov 2026)

The Configuration page put the rates and cancellation-rules cards in `.grid-2`. At a 1000px viewport each card was only ~468px wide, so `.table-wrap`'s `@container (max-width: 560px)` changed both tables into stacked card lists even on a laptop; the six-column rules table became a long, cramped stack. The page now uses one full-width column, so both tables stay tabular at laptop widths while the narrow-screen labelled-card behaviour remains intact for every other table.

`tests/test_e2e.py` gained an ADMIN-role check that signs in as `admin1`, opens `/admin/master` at 1000×700 and requires both tables to compute `display: table`. It failed before the template change with `['block', 'block']`.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_e2e.py -q -p no:cacheprovider -k admin_configuration_tables` (red) | `1 failed, 6 deselected in 6.38s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_e2e.py -q -p no:cacheprovider -k admin_configuration_tables` (green) | `1 passed, 6 deselected in 2.62s` |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | `200 passed in 155.74s (0:02:35)` |

Live browser verification after restarting the `127.0.0.1:5000` server: grid `952.667px`, both `.table-wrap` widths 951px, both tables `display: table`, `thead` `table-header-group`, no console errors. The app server was restarted so the cached Jinja template was reloaded.

## Physical camera QR test status (30 Nov 2026)

The earlier `run.py` process was cancelled, so the server was checked before recording status: `Get-NetTCPConnection -State Listen -LocalPort 5000` showed `127.0.0.1:5000`, and `curl http://localhost:5000/login` returned `HTTP_STATUS=200`. This is a localhost-only bind, not LAN/HTTPS; a phone cannot reach it and `getUserMedia` needs a secure context. The physical camera QR test remains **Pending**: phone on LAN/HTTPS, camera permission, fresh booking QR, ENTRY and EXIT scan responses, and wallet balance before/after still have to be supplied by the user. No camera scan result or wallet movement is claimed here.

## Mobile density pass (30 Nov 2026)

At 320px, Operations → Bookings filter controls were 140px tall because the narrow-screen `flex: 1 1 140px` rule targeted every `.input`/`.select` inside `.card-header`, including controls inside a column-flex `.field`; the flex basis became a height. The form was ~726px and the page 1171px. Stacked tables also gave every cell its own full-width label/value block, and `.grid-stats` fell to one 288px column.

Approved scope was a shared CSS-only pass: scope flex sizing to direct card-header controls, `.field` wrappers and controls in direct header `div`s; make stacked table rows two-column grids with 8px gaps; use two 130px-minimum KPI columns plus 0.75rem card/stat padding below 600px; keep form controls at least 44px high. No templates, JS, API or data changed; no Tailwind rebuild was needed. Design: `docs/superpowers/specs/2026-11-30-mobile-density-design.md`; plan: `docs/superpowers/plans/2026-11-30-mobile-density.md`.

Three browser regressions were added to `tests/test_browsers.py`: filter/field/form height, touch-target minimum and no horizontal overflow; two-column stacked rows with visible labels and an accessibility-tree `<thead>`; two-column KPI cards with no overflow or clipped text. A fresh Standards/Spec review caught 40–41px controls, 4px stacked gaps, header `div` controls losing the min-width reset, and missing label/a11y/clipping assertions; all four were fixed and re-verified.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k mobile_card_header_filters` (red) | `3 failed, 12 deselected in 11.40s` (controls 140px in Chromium, Firefox and WebKit) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k mobile_card_header_filters` (green) | `3 passed, 12 deselected in 10.61s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k "mobile_stacked_tables_use_two_columns or mobile_stats_use_two_columns"` (red) | `6 failed, 15 deselected in 17.64s` (`tr` was `block`; stats had one 288px track) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k mobile_card_header_filters` (touch-target red) | `3 failed, 18 deselected in 11.72s` (40px controls in all three engines) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k "mobile_card_header_filters or mobile_stacked_tables_use_two_columns or mobile_stats_use_two_columns or mobile_tables_are_stacked_cards"` | `12 passed, 9 deselected in 34.37s` |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | `209 passed in 165.38s (0:02:45)` |

Measured in a temporary Playwright server at 320px: `/admin/bookings` went from page height 1171 to 862, card 904 to 596, card header 759 to 443, field 164 to 68, and filter inputs/selects 140 to 44; `/admin/dashboard` `.grid-stats` now has `136px 136px` tracks with 86px stats; `/admin/analytics` page height went from 1998 to 1915 and its detail tables render as labelled two-column cards; `/admin/master` fits the 812px viewport. No page measured wider than 320px. These are automated Chromium measurements; iPhone Safari and Android Chrome remain external checks.

## Admin & users row spacing (30 Nov 2026)

All local commits were pushed before this change: `git push` reported `429496f..9fbb72e  main -> main`; `git status --porcelain` was empty.

At 320px, the Super Admin → Admins & users action buttons were emitted as adjacent inline elements separated only by a space, so their measured gap was 0px in Chromium, Firefox and WebKit. A long contact email had no wrap opportunity and could extend past its cell and the stacked card border. A new `tests/test_browsers.py` regression injects one ACTIVE admin with a long email and asserts at least 8px between every pair of action buttons, plus no email/cell/row/document overflow.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k admin_users_actions_and_email_fit` (red) | `3 failed, 21 deselected in 17.31s` (`minGap` 0 in all three engines) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k admin_users_actions_and_email_fit` (green) | `3 passed, 21 deselected in 11.65s` |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | `212 passed in 188.31s (0:03:08)` |

## Frontend audit execution (30 Nov 2026)

All four approved chunks were implemented in place. Focused regressions were written first (RED), then the production templates/CSS were changed (GREEN). `tests/test_frontend.py` and `tests/test_frontend_wiring.py` do not exist in this checkout, so their historical claims above are struck through; the surviving audit regressions live in `tests/test_frontend_audit.py`.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py -q --tb=line` | **31 passed in 48.20s** |
| `.\.venv\Scripts\python.exe -m pytest tests/test_a11y.py -q --tb=line` | **3 passed in 68.68s** (18 pages plus open-dialog scan) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_e2e.py -q --tb=line` | **7 passed in 17.33s** |
| `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py -q --tb=line` | **24 passed in 480.69s** (Chromium, Firefox, WebKit) |
| `.\.venv\Scripts\python.exe -m pytest -q --tb=line` | **244 passed in 596.22s (0:09:56)** |

### Login background follow-up (30 Nov 2026)

`images/Login.webp` replaced the old login gradient. No Tailwind rebuild was needed because no Tailwind utility class changed; the background rule and `.login-status` live in `app.css`.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py tests/test_a11y.py tests/test_e2e.py -q --tb=line` | **41 passed in 134.92s (0:02:14)** |
| `.\.venv\Scripts\python.exe -m pytest -q --tb=line -p no:cacheprovider` | **244 passed in 253.52s (0:04:13)** |
| Live server check after restart | `curl http://localhost:5000/login` → `HTTP_STATUS=200`; `Login.webp` → `200`; computed `.login-page` background → `url("http://127.0.0.1:5000/static/images/Login.webp")`, `cover`, `50% 50%`; `.login-status` → `rgb(255, 255, 255)`; preload present; page errors `[]` |

Not verified: physical camera QR scanning, actual wallet movement, iPhone Safari, Android Chrome, human-eye ticket sign-off, real ORDS credentials/data, and the OIC INT01 fault handler. WebKit is not Safari. Chunk 3 added seeded rows plus forced 502 responses to `tests/browser_support.py`, explicit component error states to five templates, an open-dialog axe scan, and a step-up dialog Enter-submit regression; booking-slider cross-engine parametrization already existed in `tests/test_booking_slider.py`.

### Shared authenticated-page background follow-up (30 Nov 2026)

The supplied `Login.webp` replaced the removed `Login.png` on `/login` and is now the background for every signed-in page through `body.app-page`. A light canvas-coloured overlay keeps page text readable. Attachment is `fixed` on desktop and `scroll` at 768px and below. No Tailwind rebuild was needed because no utility class changed.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py -q --tb=line -p no:cacheprovider` | **RED** before implementation (`Login.webp` absent), then **32 passed in 25.68s**; 33 tests at that point after separate revenue-report work added one; 34 after the sidebar regression |
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py tests/test_a11y.py tests/test_e2e.py -q --tb=line -p no:cacheprovider` | **43 passed in 80.05s (0:01:20)** at that point |
| `.\.venv\Scripts\python.exe -m pytest -q --tb=line -p no:cacheprovider` | First run in that tree: **1 failed, 254 passed in 320.88s (0:05:20)** — unrelated revenue chart test timed out waiting for `#lineDaily svg`; the same test passed alone in 4.43s; immediate full rerun **255 passed in 262.87s (0:04:22)** |
| Live server at `127.0.0.1:5000` | `/login` → `200`; `Login.webp` → `200`; computed `.login-page` background → `url("http://127.0.0.1:5000/static/images/Login.webp")`, `cover`, `50% 50%`; preload → `/static/images/Login.webp`; page errors `[]` |

The new regression checks the computed background on `/login` and a signed-in customer dashboard, including the overlay and both attachment modes. It does not open all 18 authenticated routes individually; they all inherit `base.html`.

### Sidebar close-control follow-up (30 Nov 2026)

Root cause: `.btn { display: inline-flex; }` is defined after `.sidebar-mobile-close { display: none; }`, so the mobile `close` button was visible on laptop widths too, where its `is-open` handler has no visual effect. The glyph is now `chevron_left`; the button is scoped so it stays hidden at ≥1024px and visible only in the drawer, and the collapsed hover expand arrow is suppressed inside the drawer media query. No Tailwind rebuild was needed.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py::test_sidebar_close_control_is_left_chevron_and_works -q --tb=short -p no:cacheprovider` | **RED** before fix (`#sidebarClose` visible at 1366px), then **1 passed in 4.27s** after the fix and hover-based re-expand step |
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py -q --tb=line -p no:cacheprovider` | **34 passed in 26.88s** |
| `.\.venv\Scripts\python.exe -m pytest -q --tb=line -p no:cacheprovider` | **256 passed in 245.80s (0:04:05)** |
| Live server at `127.0.0.1:5000` | `/login` → `200`; `/static/css/app.css` → `200` and contains the scoped `.sidebar .sidebar-mobile-close` rule |

The regression checks a 1366px laptop: the dead close button is hidden and the collapse control shows `chevron_left` and toggles `is-collapsed`. It also checks a 390px drawer: the `chevron_left` close button closes `is-open`. Hover is needed to reveal the expand arrow after collapsing, which is unchanged behaviour.

## Revenue Collection Report DOCX (30 Nov 2026)

Added `GET /api/admin/reports/revenue-download`, a docxtpl-backed three-page report, a Super Admin Analytics download button, and a static frontend regression. No Oracle schema, ORDS handler, wallet or booking code was changed. See `documents/markdown/revenue-report.md`.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py -q` | `9 passed in 0.77s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py::test_super_admin_analytics_exposes_docx_revenue_download -q` | `1 passed in 0.42s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py tests/test_frontend_audit.py tests/test_super_admin_guard.py tests/test_audit_log.py -q` | `66 passed in 29.98s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py -q` | `33 passed in 28.70s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py tests/test_e2e.py tests/test_frontend_audit.py -q` | `64 passed in 198.06s (0:03:18)` |
| `.\.venv\Scripts\python.exe -m pytest -q` (first attempt) | `1 failed, 254 passed in 303.38s` — `test_super_admin_revenue_without_vehicle_type_still_renders_daily_chart` timed out waiting for `#lineDaily svg` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py::test_super_admin_revenue_without_vehicle_type_still_renders_daily_chart -q` | `1 passed in 3.02s` |
| `.\.venv\Scripts\python.exe -m pytest -q` (clean rerun) | `255 passed in 272.95s (0:04:32)` |

The one full-suite failure did not reproduce in isolation, in the full frontend-audit suite, or in the combined browser/e2e/audit suite. Each browser test starts a fresh fake-ORDS server with fresh responses, so there is no shared-state explanation; the timeout is treated as a load-related flake, not a verified report regression.

A synthetic sample was written to `documents/samples/QSPARK_Revenue_Report_2026-11-01_to_2026-11-30.docx` from `tests/test_revenue_report.py` fixtures. `python-docx` read it back as `paragraphs 20 tables 5 images 1`. It is a layout sample only and contains no real financial data.

### Final acceptance verification (30 Nov 2026)

Real ORDS data was used; no fake financial values were added. Verification scripts were temporary files under `C:\Users\PawanSimha\AppData\Local\Temp\opencode`; generated evidence is in `documents/samples/acceptance/`.

| Check | Command / method | Result |
|---|---|---|
| Real-data generation and date-filter capture | `qspark_real_report_verify.py` with `.env` loaded and range `2026-11-01`–`2026-11-30` | `9` ORDS calls, all `HTTP 200`, all with exactly one date pair `('2026-11-01', '2026-11-30')`; 4 status calls also carried only their `status` extra param. Report bytes `43938`. |
| Reconciliation against source responses | `qspark_reconcile.py` | `PASS` for identical filters, KPI table, booking-status table, 3 collection rows, 4 floor rows, 2 vehicle rows, and `7444.57 = 7669.57 - 225.00`. |
| Word-compatible render | Microsoft Word 16.0 COM via `qspark_word_render.ps1` / `qspark_word_layout.ps1` | `PAGES=3`, `MANUAL_PAGE_BREAKS=2`, `TABLES=5`, `INLINE_SHAPES=1`; margins 72/72/90/90 pt; header `QSPARK · Revenue Collection Report`; footer `QSPARK confidential · Generated from ORDS data`. Page 1 holds KPIs, page 2 all four tables, page 3 the chart and observations. |
| Browser download | `qspark_browser_acceptance.py`, real Flask app on `localhost:5097`, signed session injected because the real password is not stored in the repo | Page rendered as SUPER_ADMIN, dates applied via `#dateFrom` / `#dateTo`, request `GET /api/admin/reports/revenue-download?date_from=2026-11-01&date_to=2026-11-30` returned `200`; filename `QSPARK_Revenue_Report_2026-11-01_to_2026-11-30.docx`, `43938` bytes, page errors `[]`. Download opened in Word COM: `PAGES=3`, `TABLES=5`, `INLINE_SHAPES=1`. |
| Unauthorized access | Flask test client in the same browser-acceptance run | no session `401`, CUSTOMER `403`, ADMIN `403`. |
| Empty real-data presentation | `qspark_real_empty.py` against real ORDS range `2026-10-01`–`2026-10-31` | Report contains `No collection data`, `No floor revenue`, `No vehicle activity`, `N/A`, and `No collection or booking activity`; Word COM still reports `PAGES=3`. |

Artifacts: `documents/samples/acceptance/QSPARK_Revenue_Report_2026-11-01_to_2026-11-30.docx`, matching PDF, and `2026-10-01_to_2026-10-31_empty.docx/pdf`. The report button is labelled `Download DOCX`, not `Download Revenue Report`; it is the revenue report control defined in the approved plan.

#### Local 404 on port 5000 (30 Nov 2026)

The `localhost:5000` server returned `404` for the download URL. Fresh app route map contained `/api/admin/reports/revenue-download`, while the live process started at `15:03:55` with `debug=False, use_reloader=False`, before `src/api/reports.py` was modified at `15:07:17`. Root cause: stale Python process with the old URL map, not a missing route.

Restarted the local server as a detached process; the first restart attempt was killed by the launcher shell's 120-second timeout, so it was relaunched independently via `Start-Process`. Verification after restart: anonymous request `401` instead of `404`; Super Admin request with `date_from=2026-11-01&date_to=2026-11-30` returned `200`, DOCX MIME type, `43,937` bytes and the selected dates; Playwright click on port 5000 produced filename `QSPARK_Revenue_Report_2026-11-01_to_2026-11-30.docx` with response `200` and no page errors.

## Revenue report redesign — DOCX + PDF (30 Nov 2026)

Approved design `documents/markdown/revenue-report-redesign-design.md`, plan `docs/superpowers/plans/2026-11-30-revenue-report-redesign.md`, feature branch `revenue-report-redesign`. One `build_revenue_report_data()` result feeds both renderers; no ORDS handler, schema, wallet or booking rule changed. ReportLab renders the PDF locally; Inter 400/600 TTFs are bundled under `src/static/fonts` and embedded in the DOCX so Word does not substitute a serif font.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py -q` (Task 1 RED) | `4 failed, 9 passed` — missing shared builder |
| same after Task 1 | `13 passed in 0.87s` |
| same after Task 2 (DOCX layout tests) | `15 passed in 0.97s` |
| same after Task 3 (PDF tests) | `17 passed in 1.55s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py tests/test_frontend_audit.py::test_super_admin_analytics_exposes_both_revenue_downloads -q` after Task 4 | `22 passed in 2.31s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py -q` after the table-width/font-embedding fix | `21 passed in 6.54s` |
| `.\.venv\Scripts\python.exe -m pytest -q` | `268 passed in 248.26s (0:04:08)` |

Real-data verification used the live ORDS configuration from `.env`, range `2026-11-01`–`2026-11-30`, and no invented values. `qspark_redesign_generate.py` recorded `18` calls (9 per format), all `HTTP 200`, all with exactly one date pair `('2026-11-01', '2026-11-30')`; the PDF and DOCX were generated from independent calls to the same builder. Source values reconciled to the rendered files: gross `₹7,669.57`, refunds `₹225.00`, net `₹7,444.57`, `61` bookings (Completed `4`, Cancelled `13`, Held+Confirmed `42`, residual Other `2` = expired). The corrected tables show `Bookings with collections` (floor sums `67`, a collection-based `COUNT(DISTINCT booking_id)`) and one `Collected amount` per vehicle row (`4-Wheeler ₹4,167.26`, `2-Wheeler ₹2,542.31`).

Both files were rendered to page images (`pymupdf`) and inspected structurally because this model cannot display raster input: every text span, image rectangle, font and drawing was extracted with coordinates from both PDFs and from the Word COM render of the DOCX. Results: ReportLab PDF `2` pages (A4 595×842 pt) with the logo at `(45,54)` on page 1 and the 1600×520 daily chart at `(45,276)–(550,440)` on page 2; Word COM `PAGES=2`, `TABLES=6`, `INLINE_SHAPES=1`, logo in both headers, chart on page 2, footer fields evaluated to `Page 1 of 2` / `Page 2 of 2`. Text stayed inside margins (`x` 50.4–557.4 pt) after fixing the DOCX table grid; fonts in the Word render are the embedded Inter subset (`___WRD_EMBED_SUB_46`) instead of Cambria. All currency, status, insight, observation and date probes were present in both formats (`documents/samples/acceptance/redesign_verification.json`).

Browser check (`qspark_redesign_browser.py`, throwaway Flask server on port 5098, injected Super Admin session): button labels `['Download Word (.docx)', 'Download PDF']`; both clicks returned `200` with filenames `QSPARK_Revenue_Report_2026-11-01_to_2026-11-30.docx` / `.pdf`, `469,389` / `144,552` bytes, page errors `[]`; DOCX reopened as `17` paragraphs, `6` tables, `1` image with the expected currency probes; PDF opened as `2` pages with `Page 2 of 2`. Unauthorized access: anonymous `401`, CUSTOMER `403`, ADMIN `403` for both endpoints. The live `localhost:5000` server was restarted before this check so the new route and template were loaded.

Artifacts: redesigned `documents/samples/acceptance/QSPARK_Revenue_Report_2026-11-01_to_2026-11-30.docx` and `.pdf` replace the earlier three-page samples; `redesign_verification.json` records the per-format probes. Not verified: human-eye sign-off of the raster pages (this model cannot view images), physical-device downloads, and iPhone Safari / Android Chrome. WebKit is not Safari.

## Centre-aligned data tables (30 Nov 2026)

User reported that the Daily collections and Floor occupancy heatmap tables looked compressed because their numeric columns were right-aligned, and asked for table data to be centred across authenticated pages. Fix: `.table th` and `.table td` now use `text-align: center` in `app.css`; `text-right` was replaced with `text-center` on every `<th>`/`<td>` in the 11 affected templates, and row-action wrappers changed from `justify-end` to `justify-center`. Non-table right-aligned values (bar-chart spans and System `dd` rows) were left unchanged.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py -q -k "row_action_cells or all_table_cells"` (RED) | `2 failed, 33 deselected in 0.55s` — old `justify-end` and `text-align: left` |
| same after fix | `2 passed, 33 deselected in 0.32s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py -q` | `35 passed in 29.63s` |
| `.\.venv\Scripts\python.exe -m pytest -q` | `269 passed in 250.67s (0:04:10)` |

A throwaway Playwright check (`qspark_center_check.py`, fake-ORDS server on port 5099, Super Admin session) evaluated computed styles on the two named tables: Daily collections cells/header `['center', 'center']`, Floor occupancy heatmap cells/header `['center', 'center', 'center', 'center', 'center']`. Tailwind was rebuilt with `tools/tailwindcss.exe`; `tailwind.css` was byte-identical because both utilities already existed. Physical-device and human visual sign-off were not performed.

## Revenue report dark ticket-style header refinement (30 Nov 2026)

Follow-up to the approved redesign: both formats now use the same dark `#0F172A` band as the parking-pass header, with the light `logo-dark.webp` variant, white title, period and generated metadata. The body remains white/pale blue, KPI labels no longer overlap their values in the PDF, and a visible `basis_note` records that collection/summary rows use the collection date while floor, vehicle and daily analytics use the booking start date. No ORDS handler, schema, wallet, booking or financial calculation changed.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py -q -k "dark_ticket_brand_band or builder"` (RED) | `3 failed, 1 passed, 19 deselected` — no dark DOCX header table, no navy PDF band, no `basis_note` |
| `.\.venv\Scripts\python.exe tools\build_revenue_report_template.py` | rebuilt `src/templates/revenue_report_template.docx` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py -q` | `23 passed in 9.47s` |
| `.\.venv\Scripts\python.exe -m pytest -q --tb=line -p no:cacheprovider` | `271 passed in 528.81s (0:08:48)` |

Fresh generation against live ORDS for `2026-11-01`–`2026-11-30` recorded `18` calls, all `HTTP 200`, every call carrying only the selected date pair plus its status filter. Both formats contain gross `₹7,669.57`, refund reversals `₹225.00`, net `₹7,444.57`, `61` bookings, the corrected `Bookings with collections` / `Collected amount` labels and the new basis note (`documents/samples/acceptance/redesign_verification.json`).

Both PDF pages and the Word COM render of both DOCX pages were rasterised and inspected structurally (this model cannot display raster input). PDF: A4 `595×842 pt`, navy band `(0,0)–(595,78)` on both pages, logo `(45,22)–(152,52)` (aspect `3.57`, matching the source `816×229`), chart `(45,359)–(550,523)`, body ends at `y=548` / `695`, no overlapping text spans after raising card leading to `18`. DOCX: Word 16.0 reported `PAGES=2`, `WORDS=206`, `TABLES=6`, `INLINE_SHAPES=1`, `SECTIONS=1`; band `(50,48)–(562,105)` on both pages, logo `(56,62)–(153,89)` (aspect `3.59`), chart `(68,340)–(543,495)`, body ends at `y=554` / `669`, no overlapping text spans. Header text on both pages is white/light on navy, and body background samples are white/pale blue.

Browser check (`qspark_redesign_browser.py`, throwaway Flask server on port 5098, injected Super Admin session): button labels `['Download Word (.docx)', 'Download PDF']`; both clicks returned `200` with filenames `QSPARK_Revenue_Report_2026-11-01_to_2026-11-30.docx` / `.pdf`, `469,899` / `118,929` bytes, page errors `[]`; DOCX reopened with the dark header band, header logo and all financial/basis probes; PDF reopened as two pages. Unauthorized access returned anonymous `401`, CUSTOMER `403`, ADMIN `403` for both endpoints.

## Branded wave header and two-page polish (30 Nov 2026)

The repeating header now uses both supplied QSPARK assets: `logo-dark.webp` remains inside the `#0F172A` navy band, and an aspect-preserved crop of `Login.webp` sits directly below as a full-width red/navy wave. No text is placed over the wave; the crimson hairline is sampled from that artwork. The shared builder also emits a gross-minus-refunds reconciliation line and a taller chart. The DOCX page-2 heading now carries `w:pageBreakBefore` instead of a standalone break paragraph, which removed the blank page Word previously inserted. No schema, ORDS handler, wallet, booking or financial calculation changed.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py -q -k "wave"` (RED) | `3 failed` — no `wave_png`, no DOCX wave table, no PDF wave image |
| `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py -q -k "reconciliation"` (RED) | `1 failed` — shared reconciliation field absent |
| `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py -q -k "blank_page"` (RED) | `1 failed` — standalone `w:type="page"` break present |
| `.\.venv\Scripts\python.exe tools\build_revenue_report_template.py` | rebuilt `src/templates/revenue_report_template.docx` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py -q` | `28 passed in 22.33s` |
| `.\.venv\Scripts\python.exe "…\qspark_wave_verify.py"` | `18` live ORDS calls, all `200`, one date pair; DOCX `2` header tables / `2` images, PDF `2` and `3` header images per page, `2` pages each, `1` `pageBreakBefore`, `0` standalone breaks, identical reconciliation, all labels in both formats, `pass: true` |
| Word 16.0 COM render | `PAGES=2`; both rendered pages saved as PNG previews |
| `.\.venv\Scripts\python.exe -m pytest -q --tb=line -p no:cacheprovider` | `276 passed in 834.65s (0:13:54)` |

Final live-ORDS reconciliation was `₹10,807.07 - ₹225.00 = ₹10,582.07` with `62` bookings. An earlier same-range snapshot reconciled to `₹7,669.57 - ₹225.00 = ₹7,444.57` with `61` bookings; the difference is one additional `₹47.50` booking charge and one additional `₹3,090.00` overtime collection written to ORDS during the session, not a calculation change. The earlier floor-count sum `67` and vehicle-type sum `₹6,709.57` came from different ORDS projections (`COUNT(DISTINCT booking_id)` on collections and `by_vehicle_type`); they were reported, not silently adjusted.

Both formats were rendered to every page and inspected structurally because this model cannot display raster input. PDF wave pixels were navy `49.0%` / red `42.6%` / white `7.2%` on both pages; DOCX wave pixels were navy `48.3%` / red `43.0%` / white `7.5%`. The logo stayed visible on navy, the chart grew to PDF `(45,407)–(550,602)` and DOCX `(68,385)–(543,569)`, and no text span overlapped another or crossed the wave. PNG previews for all four pages are in `documents/samples/acceptance/previews/`. Browser clicks again returned `200` for both buttons with page errors `[]`, and authorization was unchanged (anonymous `401`, CUSTOMER `403`, ADMIN `403`). Human-eye sign-off, physical-device downloads and iPhone Safari remain unverified; WebKit is not Safari.

## List hierarchy, dashboard and report chart fixes (30 Nov 2026)

User-reported fixes: Operations floors must read `B1, B2, B3, B4`; the B1 capacity bar must cover all 64 slots; timestamped tables must stay newest-first; cancellation rules must show active first; Customers must rank Active → Pending/Blocked → Deleted and expose an Active/Pending/Deleted dropdown; the write-backend toggle must be red; and the revenue report's daily chart labels must be readable. `BLOCKED` is grouped under the Pending dropdown option. No ORDS handler, schema, wallet rule or financial calculation changed; `ords_response()` owns the added non-time hierarchies for Flask clients.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_list_ordering.py -q --tb=short -p no:cacheprovider` (Task 1 RED) | `4 passed, 3 failed` — floors, rules and customer rank kept source order |
| same after central sorter fix | `7 passed in 2.04s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py::test_admin_dashboard_floor_bar_covers_inactive_slots_in_business_order -q --tb=short -p no:cacheprovider` (RED) | `1 failed` — only 4 bar segments, B1 gap uncovered |
| same after dashboard fix | `1 passed in 9.72s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py -q --tb=line -p no:cacheprovider` after Task 2 | `36 passed in 55.21s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py::test_write_backend_button_uses_danger_style tests/test_frontend_audit.py::test_customer_status_filter_groups_blocked_with_pending -q --tb=short -p no:cacheprovider` (RED) | `2 failed` — no status dropdown, button still `btn-secondary` |
| same after Task 3 | `2 passed in 8.67s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py -q --tb=line -p no:cacheprovider` after Task 3 | `38 passed in 57.75s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py::test_daily_chart_font_is_readable_at_report_width tests/test_revenue_report.py::test_daily_chart_shortens_day_labels_for_long_ranges -q --tb=short -p no:cacheprovider` (RED) | `2 failed` — no shared font/label helpers |
| same after Task 4 | `2 passed` inside the full revenue suite |
| `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py -q --tb=short -p no:cacheprovider` | `30 passed in 25.74s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_list_ordering.py tests/test_frontend_audit.py tests/test_revenue_report.py -q --tb=line -p no:cacheprovider` (final focused run) | `75 passed in 75.70s (0:01:15)` |
| `.\.venv\Scripts\python.exe -m pytest -q --tb=line -p no:cacheprovider` (final full run) | `284 passed in 545.90s (0:09:05)` |

`Qspark ORDS.bat` was also launched as requested. It served the app on `127.0.0.1:5000` and the browser reached `/login`; the first run was killed by the launcher's 120-second tool timeout, then relaunched with a longer timeout so it stayed up during the work. Font metrics were checked directly: Pillow size 34 renders `1,234.56` at 134 px wide and `01` at 40 px wide; the chart drops amount labels above 10 days because 11-day slots are only ~134 px, and shortens day labels above 14 days so 31-day slots (~47 px) still fit.

## Post-login destination (30 Nov 2026)

All roles now land on `/dashboard`. `rbac.LANDING` starts with `dashboard` so the server fallback (`/` and a signed-in `/login`) agrees with the AJAX handler in `login.html`; the role-specific client redirect was removed. The shared dashboard already renders `Welcome back, <first name>`; Operations and System dashboards remain reachable from navigation. `project-spec.md`, `api.md` and `frontend.md` record the confirmed override of the older role-specific landing text. Design: `docs/superpowers/specs/2026-11-30-post-login-dashboard-design.md`.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_post_login.py -q --tb=line -p no:cacheprovider` (RED before implementation) | `5 failed, 1 passed in 13.96s` — all three roles returned `/booking`, and Admin/Super Admin landed on their role dashboards without the welcome heading |
| `.\.venv\Scripts\python.exe -m pytest tests/test_post_login.py -q --tb=line -p no:cacheprovider` (GREEN) | `6 passed in 14.42s` |
| `.\.venv\Scripts\python.exe -m pytest tests/test_post_login.py tests/test_e2e.py -q --tb=line -p no:cacheprovider` | `13 passed in 54.09s` |
| `.\.venv\Scripts\python.exe -m pytest -q --tb=line -p no:cacheprovider` (final full run) | `290 passed in 531.91s (0:08:51)` |

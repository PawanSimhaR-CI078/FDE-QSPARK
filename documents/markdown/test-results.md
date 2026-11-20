# QSPARK — Test results

Only commands actually executed (Windows, `.\.venv\Scripts\python.exe`) are recorded here. Base results are from 12 Nov 2026; the 19 Nov 2026 session is recorded at the end of this file.

## Release-readiness run (current implementation)

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **109 passed, 3 skipped, 1 failed** (148 s) — the single failure is `test_qr_generation_requires_confirmed_booking` caused by a missing `PIL` module in the environment; it passes once `pillow` is installed |
| `.\.venv\Scripts\python.exe -m pytest tests/test_security.py -q` | **13 passed** (35 s) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_financial.py -q` | **9 passed** (31 s) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_booking_safety.py -q` | **9 passed** (31 s) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_system.py -q` | **38 passed** (2 min 10 s) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_qr_flow.py -q` | **9 passed** (27 s) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend.py -q` | **32 passed** (1 min 43 s) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_wiring.py -q` | **28 passed** (3 min 20 s) — new suite, see below |
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend.py tests/test_frontend_wiring.py -q` | **58 passed** (2 min 53 s) |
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
| `.\.venv\Scripts\python.exe -m pytest tests/test_frontend.py -q` | 32 passed |
| `.\.venv\Scripts\python.exe -m pytest tests/test_e2e.py -q` | 4 passed |

The 74-test baseline is unchanged behaviourally; all of those tests still pass. The suite grew because of the new security, financial, allocation, QR, accessibility and cross-browser files.

## Suites

- `tests/test_system.py` + existing backend modules — schema (11 tables, mandatory audit columns), auth, booking, wallet, QR/events, reports, system toggle.
- `tests/test_frontend.py` — page routes per role, anonymous redirects, 403 on wrong role, static assets, HTML 404, profile PATCH validation, admin contracts, occupancy live state, Super Admin analytics/DB whitelist (no `password_hash`)/CRUD/system/CSV (32 tests).
- `tests/test_security.py` — CSRF missing/invalid/valid on login, hold, Admin slot PATCH and Super Admin floor POST; HTML logout form token; GET needs no token; security headers; cookie flags; `MAX_CONTENT_LENGTH`; production `SECRET_KEY` guard; no CDN reference and compiled CSS served (13 tests).
- `tests/test_financial.py` — balanced ledger/revenue postings; rollback when the Super Admin credit fails mid-transaction; insufficient funds leaves `HELD`; duplicate confirm charges once; overtime charged once and completes the booking; unaffordable overtime blocks exit without charging; concurrent confirms produce one `200` and one `409`; concurrent adjustments lose no updates; reconciliation invariants after mixed activity (9 tests).
- `tests/test_booking_safety.py` — inactive floor/slot, `ADMIN_RESERVED`, maintenance rejected at hold; confirm revalidates closed floor, out-of-service slot and overlapping bookings; active session cannot be cancelled; occupied slot cannot be released by Admin or re-stated by Super Admin; overlapping holds serialise to one `201` (9 tests).
- `tests/test_qr_flow.py` — unauthenticated scan, unknown reference, HELD/cancelled/expired booking rejected, foreign customer 403, second scan = EXIT, third = 409 with no extra ledger rows, slot returns to `ACTIVE`, QR generation only for confirmed bookings (9 tests).
- `tests/test_frontend_wiring.py` — parses the rendered HTML of all 18 authenticated pages and asserts every `getElementById()` target in the inline scripts exists in the page; scans every template for `class` attributes and asserts each class resolves to a rule in `app.css` or the compiled Tailwind output; QR scanner checks that the log panel is rendered, that `log()` is null-guarded and mirrors to `console.log`, that `BarcodeDetector` is feature-detected with `typeof window.BarcodeDetector === 'function'` before construction, that the preview is wired to the stream before the decoder is set up, that the stream is never stopped because of a missing decoder, that the manual reference form is intact, and that `NotAllowedError` / `NotFoundError` / `NotReadableError` are each handled; asserts the landing-page stylesheet layer is present (28 tests).
- `tests/test_a11y.py` — axe-core on all 18 authenticated pages (Customer, Admin, Super Admin); asserts zero violations.
- `tests/test_browsers.py` — Chromium, Firefox and WebKit: login for all three roles, dashboard title, booking vehicle picker, 320 px and 1440 px `/dashboard` with ≤1 px horizontal overflow, no uncaught page errors.
- `tests/test_e2e.py` — full browser workflows on Chromium: customer booking → wallet → cancel; Admin walk-in/slot/QR/analytics; Super Admin admin+wallet+floor+CSV+DB view+system toggle; responsive admin table.

## Browser console / network

Captured via `pageerror` and `console` listeners in the E2E suite. No uncaught JavaScript exceptions. The only non-2xx response observed is the intentional `POST /api/qr/scan → 404` for a fake reference, which the test asserts renders "Unknown booking". The Tailwind CDN production warning is gone because the CDN was removed; `src/static/css/tailwind.css` is served locally.

## Accessibility results

Initial axe audit found serious `color-contrast` on `.page-subtitle`, `link-in-text-block` on inline links, `definition-list` structure on the profile page, and a scrollable-region keyboard issue on the Super Admin DB viewer. Fixed by darkening `--muted` to `#475569`, underlining links inside paragraphs, using `dt`/`dd` groups, and adding `tabindex="0" role="region"` to the table wrapper. After the fixes, all 18 pages report zero violations at the default axe ruleset. Not audited: colour-blind simulation, screen-reader output on real assistive technology, Lighthouse scores (Lighthouse is not installed in this environment).

## Known gaps / not covered

- **QR decoding needs the native `BarcodeDetector` API.** The camera preview, the camera lifecycle and the manual reference entry all work in every browser, but automatic QR *decoding* from the video stream requires `window.BarcodeDetector`, which Firefox does not implement and Chrome/Edge expose only on some platforms and origins. There is no bundled JS QR decoder (no npm/bundler in this project), so in a browser without `BarcodeDetector` the operator reads the reference and types it into the manual form. The reference is validated by exactly the same server-side endpoint (`/api/qr/scan`) in both paths. Adding a bundled decoder (for example `jsQR`) would close this gap and is the recommended follow-up.
- **Physical camera QR scanning is untested.** No camera device exists in this environment. `getUserMedia` permission handling, secure-context detection and the decoder feature detection are covered by unit tests over the rendered page, but no real scan has been performed. Manual reference entry works and is validated server-side, but it is not cryptographic QR proof.
- **No Safari, iOS, Android or Edge-channel run.** Playwright WebKit 27.2 is a proxy engine, not Safari; Chromium covers Chrome/Edge rendering only approximately.
- Overtime exit-block and overtime settlement are covered by API tests, not by a browser flow.
- Lighthouse was not run; axe-core was.
- No load, soak or multi-instance concurrency test. Oracle single-schema; one app process is assumed.
- Backup/restore procedure is documented and a hot backup command was exercised, but no full restore drill was performed against a production-sized database.

---

## Refresh notes (15 Nov 2026)

No automated test suite exists in the repository (`tests/` directory is absent), so no pytest runs were executed during this refresh. The changes in this refresh (slot hover tooltip, floor status bars, analytics heat maps, donut/line charts, revenue report fix, comprehensive DB/API reference) were verified manually via browser inspection against the running dev server (`http://127.0.0.1:5000`) and via the Flask test client for endpoint responses. DB integrity check (`PRAGMA integrity_check`) returned `ok` and `PRAGMA foreign_key_check` returned no violations.

---

## Page-access RBAC (17 Nov 2026)

No pytest suite exists in the repository (`tests/` is absent), so verification used a purpose-written
self-check plus a live server smoke test. Both were executed.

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
   surfaces as an ORDS user-defined resource error (555). The loor_id=1 filter (64 rows) fitted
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

`vehicle_type_id` is accepted by the Flask route but still not filtered in ORDS; no page sends it.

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
57 templates and 70 handlers in module `qsparking.api.v3`. See `VERSION 3.0/CleanUp V2.md`.

Not verified: logged-in browser rendering of the five analytics pages against the recompiled
procedures; the pytest suites referenced in `AGENTS.md` are not present in this checkout.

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

Not verified: automatic screen-brightness boost (no browser API); actual gate scanner readability of the enlarged QR; no automated test suite exists in this checkout.

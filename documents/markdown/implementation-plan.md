# QSPARK — Implementation Plan

Single implementation checklist. Do not maintain competing plan/roadmap/todo documents.

Legend: `[x]` implemented and verified by the command in `test-results.md`; `[~]` implemented with a documented gap; `[ ]` not started.

## Phase 0 — Repository and documentation audit

- [x] Inspect repository, application, database, routes, templates, JavaScript, tests.
- [x] Compare implementation to `project-spec.md` / `technical_spec.md`.
- [x] Identify obsolete endpoints, duplicated logic, unused pages (`admin_reports.html` removed; canonical `markdown/api.md`).
- [x] Back up Oracle schema before schema work (schema unchanged during frontend phase).
- [x] Record migration risks and unresolved decisions (`open_questions.md`).

## Phase 1 — Database and data-access foundation (Oracle / ORDS)

- [x] 11-table `QSPARK_*` model in `oracle/02_schema.sql`.
- [x] PK/FK/UNIQUE/CHECK/NOT NULL/defaults/indexes.
- [x] Six metadata/reserved fields at the end of every table.
- [x] Foreign keys enforced at the Oracle table level.
- [x] Safe initialization + repeatable seeding; env-driven seed passwords.
- [x] Floor/slot and vehicle-type seed data.
- [x] Secure bootstrap for Super Admin and three Admins (generated passwords printed once).
- [x] Schema tests; `markdown/db.md` generated from the executable Oracle schema.

## Phase 2 — Authentication and permissions

- [x] Login/logout/current-user endpoints and pages; `PATCH /api/auth/me` for self-service contact edits.
- [x] Werkzeug password hashing; session auth; fresh user reload per request.
- [x] CUSTOMER / ADMIN / SUPER_ADMIN authorization on APIs and page routes.
- [x] ACTIVE / BLOCKED / DELETED account handling.
- [x] Admin and Super Admin can use the normal customer booking experience (admin-on-behalf booking supported).
- [x] CSRF: Flask-WTF `CSRFProtect` on every state-changing route; `X-CSRFToken` header + `<meta name="csrf-token">`; tests in `tests/test_security.py`.

## Phase 3 — Floors, slots and availability

- [x] Floor and slot queries plus configuration APIs.
- [x] Live slot state derived from control state, bookings and events (`_LIVE_STATUS_SQL`).
- [x] Availability filtered by floor and vehicle type.
- [x] Admin maintenance/reservation with active-booking safeguards.
- [x] Super Admin floor/slot create, update, deactivate.
- [x] Delete/deactivate refuses while active bookings or an occupied vehicle exist.

## Phase 4 — Customer booking and wallet/revenue

- [x] Vehicle format/number validation on client and server.
- [x] Hold, confirm, cancel, hold expiry (30 min).
- [x] Non-overlapping slot bookings and one active booking per vehicle under `BEGIN IMMEDIATE`.
- [x] Rates captured at booking time; estimates from configured rates.
- [x] Wallet ledger with balance snapshots.
- [x] Super Admin revenue credit + `revenue_collections` written in the same transaction.
- [x] Cancellation/refund per confirmed rules.
- [x] Repeated confirm/cancel cannot double-charge.

## Phase 5 — QR, entry, exit and overtime

- [x] QR generated for confirmed bookings (`/api/qr/generate`).
- [x] Camera scanning (`BarcodeDetector`) with manual-reference fallback.
- [x] ENTRY and EXIT recorded as separate `booking_events`.
- [x] Event sequence and booking state validated.
- [x] Overtime calculated and settled atomically; exit blocked when the wallet cannot cover it.

## Phase 6 — Admin operations

- [x] Admin dashboard and floor monitoring.
- [x] Walk-in registration (name, mobile, gender, company, optional email).
- [x] Customer view/update/logical deactivation.
- [x] Slot Maintenance/Reserved/Active controls.
- [x] All-bookings view with filters.
- [x] Operational QR scanning page.
- [x] Occupancy and revenue analytics.
- [x] Restrictions enforced server-side.

## Phase 7 — Super Admin operations

- [x] Super Admin dashboard.
- [x] Admin create/update/block/unblock/logical deactivation.
- [x] User and wallet administration with explicit credit/debit and confirmation.
- [x] Booking cancellation with financial reversal (never for an entered, unexited vehicle).
- [x] Floor/slot configuration with impact confirmation.
- [x] Read-only paginated whitelisted table views with `password_hash` masked.
- [x] Overtime, floor heatmap, revenue charts from real data.
- [x] Two CSV report downloads (occupancy, revenue) streaming real rows.
- [x] ONLINE/OFFLINE control with Super Admin recovery access retained; state enforced by the API.
- [x] Q5 OFFLINE scope confirmed 27 Nov 2026: customer booking writes blocked only; gate, settlement and staff writes stay live. Docs updated, no code change.
- [x] Every privileged change audited.
- [x] Q6 overtime settlement confirmed 27 Nov 2026 (user-delegated): automatic debit at exit with insufficient-balance block; no approval UI. Docs only, no code change.

## Phase 8 — UI integration and quality verification

- [x] All pages connected to real endpoints; design system applied to every role.
- [x] Dead links and obsolete calls removed (orphan `admin_reports.html` deleted).
- [x] Role navigation and shared booking interface verified.
- [x] Automated tests: backend, frontend contract, Playwright E2E.
- [x] Security review: authorization, input validation, password exposure, table whitelist, XSS escaping.
- [x] Documentation updated: `AGENTS.md`, `project-spec.md`, `technical-spec.md`, `api.md`, `db.md`, `test-results.md`, `frontend.md`, `open-questions.md`.

## Phase 8b — Release readiness, security hardening and QA (12 Nov 2026)

- [x] CSRF protection (Flask-WTF) for every state-changing route, HTML forms and fetch; no exemptions. Tests in `tests/test_security.py`.
- [x] Compiled Tailwind CSS replaces the CDN; reproducible standalone build documented.
- [x] Financial integrity audit with atomicity, duplicate and concurrency tests (`tests/test_financial.py`).
- [x] Booking allocation safety and confirm-time revalidation (`tests/test_booking_safety.py`).
- [x] QR entry/exit state-machine tests (`tests/test_qr_flow.py`).
- [x] axe-core accessibility audit across all authenticated pages, zero violations (`tests/test_a11y.py`).
- [x] Cross-engine Playwright checks: Chromium, Firefox, WebKit (`tests/test_browsers.py`).
- [x] Session/security hardening: HttpOnly, SameSite, optional Secure, security headers, `MAX_CONTENT_LENGTH`, production secret guard, failed-login and 500 logging.
- [x] Deployment, backup and restore guide (`markdown/deployment.md`); `requirements.txt` and `.env.example` updated.
- [x] **Password rotation for exposed privileged accounts** (`admin1` ADMIN and `superadmin` SUPER_ADMIN): old credentials rejected, new credentials verified; customer accounts unaffected; audit events recorded; schema unchanged.
- [x] QR scanner camera lifecycle: preview independent of QR-decoder availability, `BarcodeDetector` feature-detected, per-error camera messages, tracks stopped on exit (`src/templates/qr_scan.html`).
- [x] Historical DOM-wiring guard item resolved: `tests/test_frontend_wiring.py` is absent in this checkout. Browser suites render all authenticated pages and `tests/test_frontend_audit.py` keeps the surviving static checks.
- [ ] Physical QR scanning on a real camera device — input method not confirmed by the user. Live scan on 27 Nov 2026 produced `ENTRY granted` and `OCCUPIED` for `QSP-20261127-072104932009-613DE730` (slot B1-12); whether the camera decoder or manual reference was used is unrecorded, and the EXIT scan is not yet verified.
- [x] Q8 QR decoder scope confirmed 27 Nov 2026 (user-delegated): keep native `BarcodeDetector` → local `jsQR` → manual reference chain already in the code. Docs corrected, no code change.
- [ ] Safari/real mobile browser verification — not performed (WebKit only).
- [x] Report business definitions confirmed 27 Nov 2026 (user-delegated): occupancy per floor and revenue per floor (`open_questions.md` Q3). No code change.
- [x] Walk-in activation model confirmed 26 Nov 2026: staff-managed, no self-service login or activation flow (`open_questions.md` Q4). No code change.

## Phase 8c — Public landing page (complete)

- [x] `GET /landing` route + `src/templates/landing.html`; `GET /` redirects there for signed-out visitors.
- [x] Sign-in links resolve to the real `login_page` endpoint (the page 500s otherwise).
- [x] Landing stylesheet added to `src/static/css/app.css` (hero, floating nav, features, value proposition, timeline, architecture, roles, tech stack, FAQ, final CTA, mobile menu dialog).
- [x] Historical class-resolution item resolved: `tests/test_frontend_wiring.py` is absent. `tests/test_frontend_audit.py` now asserts no inline hex colours and no deleted dead classes.
- [x] Hero image note resolved: it was stale. `landing.html` uses `videos/Landing.webm` plus the existing `logo-dark.webp`, `logo-light.webp` and `QR-LandingPage.webp`; all referenced assets are present. No `parking-hero.webp` reference exists.
- [x] Landing page included in the axe-core audit and responsive overflow check; both pass (`tests/test_a11y.py`, `tests/test_browsers.py`).

## Phase 9 — Phase 2 (Oracle APEX/ORDS) — complete

- [x] Plan schema migration — done (11 `QSPARK_*` tables in `NOV_2026_BATCH`).
- [x] Define ORDS APIs and auth model — done (`qsparking.api.v3`, 66 handlers).
- [x] Data-access abstraction — done (Flask proxies via `src/services/ords.py`).
- [x] Migration parity tests — done (test suites run against ORDS via Flask proxy).

## Phase 10 — Runtime write-backend cutover and system audit viewer (26 Nov 2026, complete)

- [x] Deploy `oracle/11_write_backend_setting.sql` in SQL Developer on the schema owning `qsparking.api.v3`; the service-read run produced `0 rows inserted`, three successful PL/SQL blocks and `Commit complete.`
- [x] Re-run `oracle/11_write_backend_setting.sql` after the header-transport update. User pasted the actual SQL Developer output on 26 Nov 2026: `0 rows inserted`, three successful PL/SQL blocks, `Commit complete`, and the success prompt. Clean.
- [x] Mirror the `WRITE_BACKEND='ORDS'` seed in `oracle/02_schema.sql` and `documents/markdown/db.md`.
- [x] Add `src/services/oic.py`: 31-operation pass-through registry, OAuth token cache, headers, data-envelope unwrap, one 401 retry.
- [x] Add request-scoped selector in `src/services/ords.py`; GETs and control-plane writes stay on ORDS; invalid values fail closed. The selector read uses the `X-QSPARK-Internal-Token` header.
- [x] Add `GET/PATCH /api/system/super-admin/write-backend` and exact-word + password confirmation on both sensitive toggles. Only the business field is forwarded to ORDS.
- [x] Add focused tests for routing, OIC map/client, Super Admin guard, confirmation gate and the step-up dialog source.
- [x] Update the Super Admin system page with a backend card and one page-level step-up dialog; Enter and the Confirm button both submit the form; rebuild Tailwind.
- [x] Update API, deployment and V3 documents with the implemented contract and remaining IAM assumption.
- [x] Re-run `oracle/11_write_backend_setting.sql` after switching the GET handler to `ORDS.DEFINE_PARAMETER` header binding. User reported the re-run; exact SQL Developer output was not saved in the repo.
- [x] Confirm the header GET now returns `200 {"write_backend":"ORDS"}`. Confirmed 26 Nov 2026. Root cause and resolution are recorded in `deployment.md` and `test-results.md`.
- [x] Confirm IAM accepts the token request with HTTP Basic client auth and `scope` in the body. Verified 26 Nov 2026; `src/services/oic.py` updated to match.
- [x] Verify the OAuth token request live: HTTP Basic client auth plus `scope` returns `200` with `access_token` and `expires_in`; a direct OIC `PATCH .../auth/me` returns the expected envelope. Recorded in `test-results.md`.
- [x] Deploy `oracle/12_audit_log.sql` in SQL Developer and wire `GET /api/system/super-admin/audit-log` into the System page. Direct ORDS GET and Flask route both returned `200` with 14 audit rows.
- [x] Record the backend state in `audit_logs`: a `WRITE_BACKEND_CHANGE` to `OIC` by `pawan.simha`. Reads, login and system controls stay on ORDS.
- [x] Close the Flask→OIC evidence gap with a live no-op profile write: `PATCH /api/auth/me` from a Super Admin Flask session returned `200` with `WRITE_BACKEND=OIC`, one OIC call recorded and zero ORDS PATCH calls; name unchanged. See `test-results.md`.
- [x] Browser/accessibility suites restored against the ORDS-backed app using a fake-ORDS live server (`tests/browser_support.py`): 6 e2e, 2 axe (landing + 18 pages), 3 cross-engine checks. Final browser rerun `11 passed in 137.55s`; final full suite `137 passed in 120.10s`; see `test-results.md`.
- [x] Session lifetime set to 30 minutes: `SESSION_TIMEOUT=1800` and `app.py` uses it for the absolute cap as well as the idle check. `tests/test_session_lifetime.py` proves a 25-minute session stays valid and a 31-minute one is cleared. The stored `SESSION_IDLE_TIMEOUT` row is separate. See `test-results.md` and `VERSION 3.0/OIC-INTEGRATION-MAP.md`.
- [x] Retire unused standalone `QSPARK GET TRIGGER` — user confirmed completion on 26 Nov 2026; live UI recheck found no connection under that name. No QSPARK code or integration uses it.

Do not add Phase 3+ work unless explicitly requested.

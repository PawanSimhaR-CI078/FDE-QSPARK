# CleanUp V2

Project: QSPARK — VERSION 3.0 (ORDS stays, OIC added alongside)
Owner: Pawan Simha R
Date: 2026-11-19

Scope: remove only debug/dead items. Nothing in the core product becomes deletable because of V3 itself.

## Delete now (clearly dead)

- `probe8`–`probe17` — 10 ORDS templates + 10 handlers, bind-variable test only (live DB only, not in `oracle/*.sql`)
- `qspark_probe` — standalone procedure, only those probes call it (definition removed from `oracle/08a_ords_helpers.sql`)
- `python-docx==1.2.0` — installed in `.venv`, not declared in `requirements.txt`, no imports found

## Do NOT delete — earlier list was wrong

These were previously marked "commented-out no-ops", but the repo proves they are live and used:

- `api/slots/floors` — called by `src/api/slots.py`, booking/dashboard/admin/super-admin analytics pages
- `api/bookings/my` — called by `src/api/bookings.py`, dashboard and my-bookings pages
- `api/admin/master/slots` — compatibility alias required by `AGENTS.md`; PUT child route used by `src/api/admin.py`
- `api/super-admin/analytics/revenue` — wired to `qspark_r_revenue` on 2026-11-19; used by Super Admin Dashboard and Analytics
- `slots` — legacy alias required by `AGENTS.md`

Deleting any of these breaks working pages.

## Decide before deleting

- `QSPARK_API` package — used by tests/scripts; ORDS and (future) OIC each carry their own logic, so it may become redundant, but only after OIC parity
- Duplicate template registrations — two `api/admin/users` and two `api/super-admin/...` blocks; confirm accidental vs intentional method-split
- `qspark_r_status` — unused leftover; recompiled to VALID but not wired, held back on user request

## Keep (V3 still needs them)

- All 11 `QSPARK_*` tables and 20 indexes
- 1 package (`QSPARK_API`, 7 members)
- 19 standalone PL/SQL routines (14 procedures + 5 functions), minus `qspark_probe` after cleanup
- 1 view (`QSPARK_V_SLOTS_LIVE`)
- All read/write, auth and page-access ORDS handlers
- ORDS plumbing helpers: `qspark_h`, `qspark_tpl`, `qspark_json`, `qspark_err`

## Counts before / after

| Object | Before (product) | Before (incl. probes) | After cleanup |
|---|---|---|---|
| Tables | 11 | 11 | 11 |
| Indexes | 20 | 20 | 20 |
| Packages | 1 | 1 | 1 |
| Package members | 7 | 7 | 7 |
| Standalone procedures | 14 | 14 | 13 |
| Standalone functions | 5 | 5 | 5 |
| Views | 1 | 1 | 1 |
| ORDS modules | 1 | 1 | 1 |
| ORDS templates | 57 | 67 | 57 |
| ORDS handlers | 70 | 80 | 70 |

Only the probes are removed, so the "including debug probes" column drops to the product figures; the product counts themselves are unchanged. No live endpoints were deleted.

## Deletion completed — 2026-11-19

Executed in SQL Developer as `NOV_2026_BATCH`:

- Deleted 10 probe handlers (`probe8`–`probe17`, all POST) from `qsparking.api.v3`.
- Deleted 10 probe templates (`probe8`–`probe17`).
- Dropped `qspark_probe` (was INVALID).
- Uninstalled `python-docx==1.2.0` from `.venv` (undeclared, unused).
- Repo: removed `qspark_probe` definition from `oracle/08a_ords_helpers.sql`.

Verified after deletion:

| Check | Result |
|---|---|
| Remaining probe templates | 0 |
| `QSPARK_PROBE` in `all_objects` | 0 |
| ORDS templates (module `qsparking.api.v3`) | 57 |
| ORDS handlers (module `qsparking.api.v3`) | 70 |
| Standalone procedures | 13 |

No application pages or endpoints were removed.

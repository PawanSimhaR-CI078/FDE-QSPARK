# CleanUp V2

Project: QSPARK — VERSION 3.0 (ORDS stays, OIC added alongside)
Owner: Pawan Simha R
Date: 2026-11-19

Scope: remove only debug/dead items. Nothing in the core product becomes deletable because of V3 itself.

## Delete now (clearly dead)

- `probe8`–`probe17` — 10 templates + 10 handlers, used only to test bind variables
- `qspark_probe` — standalone procedure, only those probes call it
- 5 commented-out no-op templates that still respond as empty routes:
  - `api/slots/floors` (GET)
  - `slots` (GET)
  - `api/bookings/my` (GET)
  - `api/admin/master/slots` (GET)
  - `api/super-admin/analytics/revenue` (GET)
- `python-docx==1.2.0` — installed in `.venv`, not declared in `requirements.txt`, no imports found

## Decide before deleting

- `QSPARK_API` package — used by tests/scripts; ORDS and (future) OIC each carry their own logic, so it may become redundant, but only after OIC parity is reached
- Duplicate template registrations — two `api/admin/users` and two `api/super-admin/...` blocks around ids 22741/22742; confirm accidental vs intentional method-split
- Legacy aliases — `slots`, `api/admin/master/*`; `AGENTS.md` says keep them working, revisit only if no caller remains

## Keep (V3 still needs them)

- All 11 `QSPARK_*` tables and 20 indexes
- 1 package (`QSPARK_API`, 7 members)
- 19 standalone PL/SQL routines (14 procedures + 5 functions)
- 1 view (`QSPARK_V_SLOTS_LIVE`)
- All read/write, auth and page-access ORDS handlers
- ORDS plumbing helpers: `qspark_h`, `qspark_tpl`, `qspark_json`, `qspark_err` (ORDS is retained)

## Counts before / after

| Object | Now (product) | After cleanup | Change |
|---|---|---|---|
| Tables | 11 | 11 | — |
| Indexes | 20 | 20 | — |
| Packages | 1 | 1 | — |
| Package members | 7 | 7 | — |
| Standalone procedures | 14 | 13 | −1 (`qspark_probe`) |
| Standalone functions | 5 | 5 | — |
| Views | 1 | 1 | — |
| ORDS modules | 1 | 1 | — |
| ORDS templates | 57 | 52 | −5 (no-ops) −10 (probes) = −15 |
| ORDS handlers | 70 | 65 | −5 (no-ops) −10 (probes) = −15 |

Reference only (before cleanup, including debug probes): templates 67, handlers 80.

Note: the 52/65 figures assume both the 10 probes and the 5 commented-out no-op templates are removed, and that the duplicate registrations and legacy aliases are kept. Deleting duplicates would lower them further.

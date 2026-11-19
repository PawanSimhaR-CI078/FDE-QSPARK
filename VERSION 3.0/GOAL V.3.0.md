# GOAL V.3.0 — OIC-only middleware, ORDS retained internally

Status: confirmed CEO direction / implementation pending
Owner: Pawan Simha R
Date: 2026-11-19

## CEO directive (confirmed 19 Nov 2026)

> "Every procedure, table, view and database object need to be called from OIC only."

Meaning used in this document:

- OIC becomes the **single application-facing entry point** for QSPARK data access.
- Flask must not call Oracle tables, views, procedures, functions or ORDS URLs directly for data.
- ORDS objects are **not deleted**. In Phase A they are called **only by OIC**, so the existing UI/JSON contracts stay unchanged.
- Phase B replaces the OIC → ORDS hop with OIC → Oracle DB using `CLOB`-returning wrapper functions. No ORDS/DB object is removed without a separate approved change and a verified backup.

Open confirmation: if "OIC only" means ORDS must disappear from the runtime from day 1, Phase B becomes mandatory immediately and is slower. Do not delete ORDS until that is answered and the `v2.0.0` backup is verified.

## Current state

- Data access today: Flask → ORDS module `qsparking.api.v3` → Oracle schema `NOV_2026_BATCH`.
- 1 ORDS module, 57 templates / 70 handlers (debug probes deleted 2026-11-19), 11 tables, 1 package, 18 standalone PL/SQL routines (13 procedures + 5 functions), 1 view.
- Analytics reads wired to procedures: `qspark_r_heatmap`, `qspark_r_overtime`, `qspark_r_overview`, `qspark_r_revenue` — all VALID.
- No OIC connection or integration exists yet.

## Conflict with the current baseline

`technical-spec.md`, `api.md` and `src/services/ords.py` describe the V2 truth: Flask proxies data calls to ORDS. The CEO directive supersedes that for V3. The safe migration is to keep the same JSON contracts and change only who calls ORDS first: Flask stops, OIC starts. No UI or endpoint contract changes.

## Object coverage — what "every object called from OIC" means here

| Object group | Count | Required V3 handling |
|---|---:|---|
| QSPARK tables | 11 | Never called by Flask/browser directly. Read/write only through OIC-exposed operations and DB wrappers. |
| View `QSPARK_V_SLOTS_LIVE` | 1 | Add a thin `CLOB`-returning JSON wrapper; OIC calls the wrapper, not the view. |
| Package `QSPARK_API` | 1 (7 members) | Keep the logic. Add `CLOB` wrappers only where the OIC DB adapter needs JSON. Do not duplicate business rules. |
| Standalone procedures/functions | 18 (13 + 5) | Same rule: keep logic, wrap the output as JSON for OIC. Existing `OWA_UTIL`/`HTP.p` handlers cannot be consumed by the OIC DB adapter. |
| ORDS module `qsparking.api.v3` | 57 / 70 | Phase A: OIC calls these REST endpoints. Phase B: each maps to a DB wrapper. Keep all aliases. |
| Flask routes | 11 local + 63 proxied | Auth, QR PNG and CSV rendering stay in Flask, but their data comes from OIC. All 63 data calls go through one backend adapter. |

## Integration shape — chosen

- **One generic OIC dispatcher** accepts `method`, `path`, `query`, `body` and server-derived actor identity, then maps to an existing ORDS endpoint in Phase A.
- Optional **three role facades** (`/qspark/superadmin/*`, `/qspark/admin/*`, `/qspark/user/*`) are allowed, but only as thin wrappers that call the dispatcher with the role fixed by the endpoint.
- Role is **never** taken from a caller header/body. Flask derives it from the session/DB and OIC enforces the facade scope.
- Rejected: one OIC integration per table/view/procedure, and three mega-integrations containing SQL or business switches. Both duplicate routing logic and create a large blast radius.

## Fastest safe sequence

| Step | You do | I do (after agent switch) | Exit criteria |
|---|---|---|---|
| 0. Confirm wording | Answer whether ORDS must be fully removed from runtime, or only hidden behind OIC | Record the answer here | One decision recorded |
| 1. Verify backup | Check `QSPARK_v2_*.log` has no `ORA-`; confirm ORDS CSV has 70 rows | `backup-before-v3.md` already corrected | Backup signed off |
| 2. Phase A connection | Create OIC REST connection to ORDS; give me the OIC base URL + auth model | Add `DATA_BACKEND=OIC`, OIC client, health check, normalized errors | `/api/auth/me`, `/api/slots/floors`, dashboard parity |
| 3. Flip default | Set `DATA_BACKEND=OIC` in the environment | Keep `ORDS` as reversible fallback behind the flag | All 63 proxied routes return identical JSON/status |
| 4. Phase B wrappers | Create OIC DB connection; give me connectivity details | Generate `CLOB` wrapper SQL for each procedure/view used by the app | OIC DB adapter consumes JSON directly |
| 5. Cut over | Switch to `DATA_BACKEND=OIC_DB` after parity | Do not delete ORDS objects | App works with ORDS untouched and unused by Flask |
| 6. Close out | Run smoke/parity checks | Update `api.md`, `deployment.md`, `test-results.md` | Docs match live behavior |

## Out of scope

- Deleting ORDS, the 11 tables, or any existing handler.
- Changing the frontend contract or UI behaviour.
- ~~Removing the `probe8`–`probe17` handlers~~ — completed 2026-11-19 (see `CleanUp V2.md`).

## Open items before build

- **Open confirmation:** strict no-ORDS-at-runtime, or OIC-fronted ORDS as the interim?
- OIC tenancy URL, credential model and DB connectivity (private endpoint / ATP wallet).
- Exact OIC auth between Flask and OIC (internal token + actor identity, same standard as ORDS).
- Parity test strategy: route-by-route compare status + JSON body against the ORDS baseline before flipping the default.

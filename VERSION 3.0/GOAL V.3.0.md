# GOAL V.3.0 — Switchable Middleware (ORDS ↔ OIC)

Status: goal / not implemented
Owner: Pawan Simha R
Date: 2026-11-19

## The ask

CEO wants a major update: keep the working ORDS integration, but add OIC (Oracle Integration Cloud) as an alternative middleware between the Flask app and Oracle DB, with a switch to choose between them at any time.

## Understanding (8 points)

1. The full flow becomes: Flask app → (ORDS or OIC) → Oracle DB, with ORDS staying as-is.
2. OIC side needs an Oracle DB connection plus one integration per operation (or a generic one) mirroring the ORDS handlers.
3. The app gets a backend selector (env/config flag) that routes each data call to either ORDS REST or the OIC integration endpoint.
4. Both backends must share identical request/response contracts so pages and JS need no changes when switching.
5. Auth differs: ORDS uses the internal token + actor headers; OIC needs its own security policy (basic/OAuth/token) configured on the connection.
6. Error handling and status codes must be normalized so the UI shows the same messages either way.
7. Feature flag must be reversible at runtime/config, defaulting to ORDS, with a health check per backend.
8. Deliverables: OIC connections + integrations, adapter layer in Flask, config switch, parity tests, and updated docs (api.md, deployment.md).

## Current state

- Data access today: Flask → ORDS module `qsparking.api.v3` → Oracle schema `NOV_2026_BATCH`.
- 1 ORDS module, 57 templates / 70 handlers (debug probes deleted 2026-11-19), 11 tables, 1 package, 18 standalone PL/SQL routines (13 procedures + 5 functions), 1 view.
- Analytics reads wired to procedures: `qspark_r_heatmap`, `qspark_r_overtime`, `qspark_r_overview`, `qspark_r_revenue` — all VALID.
- No OIC connection or integration exists yet.

## Out of scope

- Deleting ORDS, the 11 tables, or any existing handler.
- Changing the frontend contract or UI behaviour.
- ~~Removing the `probe8`–`probe17` handlers~~ — completed 2026-11-19 (see `CleanUp V2.md`).

## Open items before build

- OIC tenancy URL, credential model and connectivity to the DB (private endpoint / ATP wallet).
- Which integration granularity: one OIC integration per ORDS handler, or one generic dispatcher.
- Exact backend switch mechanism (env var vs runtime admin setting).
- Parity test strategy across both backends.

# CTO decision — revised V3 middleware split

Date recorded: 2026-11-20 (decision made 2026-11-19)
Source: user relayed CTO guidance.

## Decision

> Do everything through OIC only will take too long. Use ORDS for all GET operations. Use full OIC only for PUT/DELETE operations. Create one project folder inside OIC and keep all connections and integrations inside it.

## Architecture now

```text
Browser → Flask
            ├── GET  → ORDS module qsparking.api.v3 → Oracle NOV_2026_BATCH
            └── POST/PUT/PATCH/DELETE → OIC project → Oracle ATP adapter → Oracle NOV_2026_BATCH
```

## CEO microservice directive (20 Nov 2026)

One functional flow — booking — is built as a microservice: parent `QSPARK_BOOKING_FLOW_V1` with two child integrations, `QSPARK_SLOTS_READ_V1` (get slots, calls ORDS) and `QSPARK_BOOKING_WRITES_V1` (book). Each child has its own error scope; unhandled errors bubble to the parent scope, which stops the flow and returns `{code, step, error}`. Downstream error logging is delegated to the org-provided Common Error Handler (`COMMON_ERROR_HANDLER` V1.0.1 in `INTEGRATION_CEH`), called from each fault handler; no notify/email scope inside QSPARK. Every other domain remains an individual pass-through integration. Final inventory: **3 connections (all created), 8 integrations, 33 operations**.

## What changed from earlier plan

| Earlier idea | Now |
|---|---|
| One OIC GET dispatcher with 34 switch cases | **Cancelled.** GETs stay on ORDS; the only OIC GET is the microservice child `QSPARK_SLOTS_READ_V1`. |
| Six independent write integrations only | **Revised.** Six pass-through writes plus 2 booking-microservice integrations = 8 total. |
| `QSPARK GET TRIGGER` reserved for GETs | **Unchanged/standalone.** Create `QSPARK WRITE TRIGGER` (REST Trigger) inside the project for all 8 integrations. |
| No ORDS invoke connection | **Revised.** `QSPARK ORDS` (REST Invoke) is required by the slots child. |
| OIC DB connection called from standalone integrations | **Done.** `Qspark Database` created inside project `QSPARK Management System` (Trigger + Invoke, tested). |

## Assumptions

- “PUT and DELETE” means **all state-changing methods**: POST, PUT, PATCH and DELETE. Login and QR scan are therefore OIC integrations even though they are reads at the SQL level.
- Flask still owns session cookies, CSRF and page rendering. OIC only receives server-to-server calls with an internal token and `X-QSPARK-Actor-Id`.
- ORDS stays installed and is the only read path. No ORDS object is deleted in this phase.
- **Switchable writes (user requirement, 20 Nov 2026):** `WRITE_BACKEND=ORDS|OIC`, default `ORDS`. The same 4 Flask write functions in `src/services/ords.py` dispatch to ORDS or OIC; all ~40 call sites stay unchanged. Keep the ORDS write handlers runnable at all times so rollback is a one-line env change. No code edit or redeploy to switch.

## Resolved

- `POST /api/auth/login` goes through OIC (`sp_login`).
- CSV exports stay on ORDS (they are GETs).
- Project name confirmed by user: **`QSPARK Management System`**.
- Slot availability gets one OIC child integration; all other GETs stay on ORDS.

## Status log

| Date | Event |
|---|---|
| 2026-11-19 | CTO revised plan: GET→ORDS, writes→OIC, one project. |
| 2026-11-20 | Oracle docs reviewed; 6 write integrations mapped; GET dispatcher cancelled. |
| 2026-11-20 | CEO microservice directive; map re-cut to 3 connections / 8 integrations / 33 operations. |

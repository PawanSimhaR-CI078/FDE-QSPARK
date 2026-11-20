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

## What changed from earlier plan

| Earlier idea | Now |
|---|---|
| One OIC GET dispatcher with 34 switch cases | **Cancelled.** GETs stay on ORDS, so 0 OIC GET integrations. |
| Three separate write integrations + one GET | **Revised.** 6 write integrations, all inside one OIC project. |
| `QSPARK GET TRIGGER` reserved for GETs | **Repurpose** as `QSPARK WRITE TRIGGER` (REST Trigger) for all write integrations. |
| OIC DB connection called from standalone integrations | **Move/copy** `QSPARK DATABASE` into the project. |

## Assumptions

- “PUT and DELETE” means **all state-changing methods**: POST, PUT, PATCH and DELETE. Login and QR scan are therefore OIC integrations even though they are reads at the SQL level.
- Flask still owns session cookies, CSRF and page rendering. OIC only receives server-to-server calls with an internal token and `X-QSPARK-Actor-Id`.
- ORDS stays installed and is the only read path. No ORDS object is deleted in this phase.

## Need confirmation

- Should `POST /api/auth/login` go through OIC, or stay on ORDS with the other reads?
- Should CSV exports stay on ORDS (they are GETs)? Assumed yes.
- Confirm the OIC project name. Suggested: `QSPARK_V3`.

## Status log

| Date | Event |
|---|---|
| 2026-11-19 | CTO revised plan: GET→ORDS, writes→OIC, one project. |
| 2026-11-20 | Oracle docs reviewed; 6 write integrations mapped; GET dispatcher cancelled. |

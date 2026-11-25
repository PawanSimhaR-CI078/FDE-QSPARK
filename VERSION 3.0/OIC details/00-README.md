# QSPARK OIC details — index

Status: live research notes; updated from Oracle Integration 3 docs on 2026-11-20
Owner: Pawan Simha R
Purpose: single place to understand how OIC works and how QSPARK V3 will use it.

## Current decision (CTO 19 Nov 2026; CEO microservice directive 20 Nov 2026)

- **GET operations:** stay on ORDS. Flask → ORDS → Oracle. One exception: `QSPARK_SLOTS_READ_V1`, a child of the booking microservice, calls ORDS through `QSPARK ORDS` (REST Invoke).
- **Write operations:** use OIC only. Flask → OIC → Oracle ATP adapter.
- **One functional flow — booking — is a microservice:** parent `QSPARK_BOOKING_FLOW_V1` with two children, `QSPARK_SLOTS_READ_V1` (get slots) and `QSPARK_BOOKING_WRITES_V1` (book). Each child has its own error scope; errors bubble to the parent, which stops and returns a structured error. No notify/email scope.
- All connections and integrations live in **one OIC project**. Final inventory: **3 connections (all created), 8 integrations, 33 operations**.
- ORDS is not deleted; it remains the read path. Frontend shows its own confirmation message; no email is built here.

## Files

| File | Contents |
|---|---|
| `01-CTO-decision.md` | Revised architecture, assumptions, what changed. |
| `02-oic-fundamentals.md` | OIC concepts: projects, integrations, connections, adapters, actions. |
| `03-projects-and-connections.md` | Project creation, connection roles, sharing, our connection inventory. |
| `04-rest-trigger-patterns.md` | REST trigger, multi-operation pick action, switch/if-else, headers, limits. |
| `05-atp-database-adapter.md` | Wallet connection, stored procedures, `CLOB` OUT wrappers, caveats. |
| `06-integration-map-revised.md` | Final connection/integration map under the CTO decision. |
| `07-build-runbook.md` | Click-by-click build order and you/AI split. |
| `08-source-links.md` | Every Oracle doc/PDF used, grouped by topic. |
| `09-glossary-and-gotchas.md` | Terms, limits and anti-patterns. |
| `10-operations-security-monitoring.md` | Activation/tracing, versioning, observability, Flask→OIC auth, limits, daily workflow. |
| `11-verified-build-pattern.md` | Repeatable trigger/invoke/map/test pattern proven on INT05 and INT04. |
| `operation-config-template.md` | Exact reply format for operation setup details (section F). |

## Update rules

1. Add a dated entry to `01-CTO-decision.md` when leadership changes the architecture.
2. Update `06-integration-map-revised.md` whenever an OIC object is created/renamed.
3. Never store passwords, wallet files or tokens in this folder.
4. Prefer Oracle docs links from `08-source-links.md` over blog posts.

## Related repo files

- `VERSION 3.0/GOAL V.3.0.md` — overall V3 goal.
- `VERSION 3.0/OIC-INTEGRATION-MAP.md` — object inventory and status.
- `VERSION 3.0/CleanUp V2.md` — V2 baseline cleanup record.
- `VERSION 3.0/backup-before-v3.md` — QSPARK-only backup procedure.

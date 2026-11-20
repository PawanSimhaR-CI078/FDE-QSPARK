# GET-via-ORDS plan, mapping answer and multiverb capacity

Added 2026-11-20. Interpretation: "Git operations" in the request means **HTTP GET operations** (ORDS), not version control.

**Scope re-confirmed 20 Nov 2026:** every GET via ORDS only; POST, PUT, PATCH and DELETE via OIC only; one OIC project containing all connections including the DB connection. This plan is final for the middleware split.

## 1. The short answer on GETs

**GETs need no build and no mapping.** They already exist and work.

- `oracle/08b_ords_reads.sql` creates **34 GET handlers** (33 routes + the legacy `slots` alias), backed by 5 reusable read procedures.
- Under the CTO decision, Flask keeps calling ORDS for all GETs. There is **zero OIC work** for GETs: no integration, no REST trigger, no mapper, no wrapper.
- Therefore "mapping for GET operations" does not arise. ORDS handlers are already SQL → JSON; Flask consumes the JSON as-is.

| GET task | Time today |
|---|---:|
| Create OIC project + move `QSPARK DATABASE` into it (you) | 15–30 min |
| Smoke-test 3–5 critical GET routes through ORDS | 15–30 min |
| Full check of all 34 GET handlers (scripted) | 30–60 min |
| **GET side total** | **~1–1.5 h — yes, finish today** |

If we ignored the CTO decision and pushed GETs into OIC: 34 operations ÷ 11 per multiverb integration = **4 extra integrations**, each needing request-param config, response schema and mapper edges — roughly **6–11 h** of console work plus wrappers. Cancelled; do not build.

## 2. Mapping answer for writes (where mapping really exists)

Each of the 29 write operations needs exactly two mapper edges:

1. Trigger input (path/query params + JSON body + `X-QSPARK-Actor-Id`) → wrapper IN params (`p_actor_id`, `p_payload`, `p_dummy`).
2. Wrapper `p_json OUT CLOB` → REST response body.

| Mapping work | Estimate |
|---|---:|
| Simple operations (3–5 params, small body) | 8–12 min each |
| Operations with JSON body or several template params | 15–25 min each |
| 29 operations average | **5–7 h** |
| Activation, test instances, fix cycles | 1–2 h |
| **OIC write integration + mapping total** | **6–9 h** |

This is the bottleneck and is manual console work by you.

## 3. Multiverb capacity plan

Oracle REST Adapter limit: **maximum 11 operations per integration** when multi-resource/verb mode is enabled. Combination of resource + verb = one operation.

| Integration | Operations | Spare slots |
|---|---:|---:|
| `QSPARK_AUTH_V1` | 2 | 9 |
| `QSPARK_BOOKING_WRITES_V1` | 5 | 6 |
| `QSPARK_ADMIN_USERS_V1` | 4 | 7 |
| `QSPARK_ADMIN_CONFIG_V1` | 4 | 7 |
| `QSPARK_SUPER_ADMIN_ADMINS_V1` | 4 | 7 |
| `QSPARK_SUPER_ADMIN_INFRA_V1` | 10 | **1** |
| **Total** | **29** | — |

Rules:
- All six groups are under 11; no split needed today.
- `QSPARK_SUPER_ADMIN_INFRA_V1` has one spare slot. If a 30th write appears, it goes there; a 31st requires a seventh integration.
- Do **not** use Switch/If-Else to emulate dozens of endpoints. Multiverb branches are the intended mechanism; Switch is only for internal branching inside one operation.
- Every operation needs business identifiers (`actor_id`, `booking_ref`, `operation`) before activation.
- Configure path/query parameters in the wizard or they will not appear in the mapper.

## 4. What to do, in order

1. **Create the project.** OIC → Projects → Add → Create → New project → name `QSPARK_V3` → Create.
2. **Put the DB connection inside it.** From standalone `QSPARK DATABASE`, use Move/Copy to project if the console offers it; otherwise, inside the project: Connections → Add → Oracle Autonomous ATP, role **Invoke**, upload wallet, use the low-profile service name from `tnsnames.ora`, then **Test**. Keep the exact name `QSPARK DATABASE`.
3. **Do not create any GET integration.** Leave `QSPARK GET TRIGGER` untouched until we decide to repurpose it as the write trigger.
4. **Verify GETs are intact.** With the app running, hit a few ORDS-backed routes (e.g. `/api/auth/me`, `/api/slots/floors`, dashboard) and compare to the V2 baseline. No code change needed.
5. **Confirm to me** the project name and that the DB connection test passed; I will update `VERSION 3.0/OIC-INTEGRATION-MAP.md` and the object map with the live status.

## 5. Today verdict

| Goal | Today? |
|---|---|
| OIC project created + DB connection inside it | Yes — 15–30 min |
| All GET operations confirmed on ORDS, no mapping | Yes — 30–60 min |
| 29 wrapper procedures generated in repo | Yes (me) + 20–30 min for you to compile |
| 6 multiverb integrations + 29 mappings activated | **No** — 6–9 h of console work |
| Full write cutover with parity tests | **No** — next session |

Realistic today: project + GET verification + wrapper SQL (~2–3 h total), then stop. The write integrations and their mappings need a dedicated block tomorrow.

## Sources

- ORDS read inventory: `oracle/08b_ords_reads.sql` (34 GET handlers).
- Multiverb limit and wizard behaviour: `04-rest-trigger-patterns.md`, `08-source-links.md` (REST Adapter section).
- Revised object map: `06-integration-map-revised.md`.

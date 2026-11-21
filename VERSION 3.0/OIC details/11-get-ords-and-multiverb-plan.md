# GET-via-ORDS plan, mapping answer and multiverb capacity

Added 2026-11-20. Interpretation: "Git operations" in the request means **HTTP GET operations** (ORDS), not version control.

**Scope re-confirmed and extended 20 Nov 2026:** every GET via ORDS only except the booking microservice child `QSPARK_SLOTS_READ_V1`, which calls ORDS through `QSPARK ORDS`; POST, PUT, PATCH and DELETE via OIC only; one OIC project containing all connections including the DB connection. CEO directive adds one parent orchestration for booking with child integrations and per-scope error handling. Final inventory: 3 connections, 8 integrations, 33 operations.

## 1. The short answer on GETs

**GETs need no build and no mapping for Flask.** They already exist and work.

- `oracle/08b_ords_reads.sql` creates **34 GET handlers** (33 routes + the legacy `slots` alias), backed by 5 reusable read procedures.
- Flask keeps calling ORDS for all GETs directly. There is **one OIC GET job**: `QSPARK_SLOTS_READ_V1`, a child of the booking microservice that reads slot availability through `QSPARK ORDS` so the parent can pass a slot list to the user. It is not a replacement for the ORDS read path.
- The 34 ORDS handlers stay live; ORDS remains SQL → JSON and Flask consumes it as-is.

| GET task | Time today |
|---|---:|
| Create OIC project + DB connection — **done 2026-11-20** | 0 min remaining |
| Smoke-test 3–5 critical GET routes through ORDS | 15–30 min |
| Full check of all 34 GET handlers (scripted) | 30–60 min |
| **GET side total** | **~1–1.5 h — yes, finish today** |

If we ignored the CTO decision and pushed GETs into OIC: 34 operations ÷ 11 per multiverb integration = **4 extra integrations**, each needing request-param config, response schema and mapper edges — roughly **6–11 h** of console work plus wrappers. Cancelled; do not build.

## 2. Mapping answer for writes (where mapping really exists)

Each of the 31 write operations needs exactly two mapper edges:

1. Trigger input (path/query params + JSON body + `X-QSPARK-Actor-Id`) → wrapper IN params (`p_actor_id`, `p_payload`, `p_dummy`).
2. Wrapper `p_json OUT CLOB` → REST response body.

| Mapping work | Estimate |
|---|---:|
| Simple operations (3–5 params, small body) | 8–12 min each |
| Operations with JSON body or several template params | 15–25 min each |
| 31 operations average | **5–7 h** |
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
| `QSPARK_ADMIN_CONFIG_V1` | 6 | 5 |
| `QSPARK_SUPER_ADMIN_ADMINS_V1` | 4 | 7 |
| `QSPARK_SUPER_ADMIN_INFRA_V1` | 10 | **1** |
| `QSPARK_SLOTS_READ_V1` | 1 | 10 |
| `QSPARK_BOOKING_FLOW_V1` | 1 | 10 |
| **Total** | **33** | — |

Rules:
- All six pass-through groups are under 11; no split needed today. The microservice parent and child have 1 operation each.
- `QSPARK_SUPER_ADMIN_INFRA_V1` has one spare slot. If a 32nd write appears, it goes there; a 33rd write requires a seventh integration.
- Do **not** use Switch/If-Else to emulate dozens of endpoints. Multiverb branches are the intended mechanism; Switch is only for internal branching inside one operation.
- Every operation needs business identifiers (`actor_id`, `booking_ref`, `operation`) before activation.
- Configure path/query parameters in the wizard or they will not appear in the mapper.

## 4. What to do, in order

1. **Project created:** `QSPARK Management System` (2026-11-20).
2. **DB connection done:** `Qspark Database` created inside the project with role Trigger + Invoke (we use Invoke only), wallet + password, test passed.
3. **Create only the one microservice GET child** (`QSPARK_SLOTS_READ_V1`). Leave standalone `QSPARK GET TRIGGER` untouched; all other GETs stay on ORDS.
4. **Verify GETs are intact.** With the app running, hit a few ORDS-backed routes (e.g. `/api/auth/me`, `/api/slots/floors`, dashboard) and compare to the V2 baseline. No code change needed.
5. **Confirm to me** the project name and that the DB connection test passed; I will update `VERSION 3.0/OIC-INTEGRATION-MAP.md` and the object map with the live status.

## 5. Today verdict

| Goal | Today? |
|---|---|
| OIC project created + DB connection inside it | Yes — 15–30 min |
| All GET operations confirmed on ORDS, no mapping | Yes — 30–60 min |
| 31 wrapper procedures generated in repo | Yes (me) + 20–30 min for you to compile |
| 6 pass-through integrations + 31 mappings activated | **No** — 6–9 h of console work |
| Booking microservice (slots child + orchestration parent) | **No** — after the pass-through integrations |
| Full write cutover with parity tests | **No** — next session |

Realistic today: project + GET verification + wrapper SQL (~2–3 h total), then stop. The write integrations and their mappings need a dedicated block tomorrow.

## Sources

- ORDS read inventory: `oracle/08b_ords_reads.sql` (34 GET handlers).
- Multiverb limit and wizard behaviour: `04-rest-trigger-patterns.md`, `08-source-links.md` (REST Adapter section).
- Revised object map: `06-integration-map-revised.md`.

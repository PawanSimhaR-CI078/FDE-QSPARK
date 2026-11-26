# GOAL V.3.0 — OIC writes, one booking microservice, ORDS reads

Status: confirmed 2026-11-20 / Flask cutover implemented 2026-11-26
Owner: Pawan Simha R
Updated: 2026-11-26

## Leadership directives

1. **CEO (19 Nov 2026):** "Every procedure, table, view and database object need to be called from OIC only."
2. **CTO revision (19 Nov 2026):** doing everything through OIC takes too long. Use ORDS for GETs, full OIC for state-changing methods, and keep all OIC objects in one project.
3. **CEO (20 Nov 2026):** integrations must follow a microservice shape. One functional flow is enough for now: **booking**. A parent integration owns the flow and connects two child integrations — get slots, book — each with its own error scope. Errors from children bubble to the parent, which stops the flow and returns a structured error. Downstream audit/table handling of that error is not our part. There is no notify/email scope.
4. **User (20 Nov 2026, implemented 26 Nov):** writes must be switchable between ORDS and OIC at any time via `WRITE_BACKEND=ORDS|OIC` (default `ORDS`), with no code edit or redeploy. The selector is a database row managed by a Super Admin; an environment variable of the same name is an ops hard override.

## Architecture now

```text
Browser → Flask
   ├── GET                       → ORDS (all reads)
   │                               └── slot availability child: OIC QSPARK_SLOTS_READ_V1 → ORDS
   ├── login / re-auth            → ORDS (password hash verified in Flask)
   ├── page access / status       → ORDS (recovery control plane)
   ├── WRITE_BACKEND toggle       → ORDS (Super Admin, exact word + password)
   └── other writes               → ORDS or OIC by stored WRITE_BACKEND (+ env override)
                                     └── OIC: INT03–INT08 → Qspark Database → Oracle
```

Flask still owns session cookies, CSRF, page rendering and all existing JSON/status contracts. ORDS stays installed; nothing is deleted.

## Booking microservice (the orchestrated flow)

```text
QSPARK_BOOKING_FLOW_V1
   ├─ QSPARK_SLOTS_READ_V1      get slots (calls ORDS via QSPARK ORDS)
   └─ QSPARK_BOOKING_WRITES_V1  book (hold + confirm)
```

- Each child has its own fault handler.
- Parent has one scope per step plus a global fault handler. Any child error bubbles to the parent, which stops the flow and returns `{code, step, error}`.
- Downstream audit/table handling of that error is not our part. No notify scope, no email logic; the frontend shows its own confirmation message.
- The hold+confirm atomicity decision (combined PL/SQL procedure vs saga compensation) is still open.

All other domains are individual pass-through integrations: Auth, Admin Users, Super Admin Admins, Admin Config, Super Admin Infra.

## Final OIC inventory

| Item | Count | Status |
|---|---:|---|
| Projects | 1 | `QSPARK Management System` created |
| Connections | 3 | all created (`Qspark Database`, `QSPARK WRITE TRIGGER`, `QSPARK ORDS`) |
| Integrations | 8 | all activated and verified (INT01–INT08) |
| Multiverb write operations | 31 | wrappers compiled VALID; Flask uses INT03–INT08 |
| Slot-availability GET in OIC | 1 | built and verified (INT02 child) |
| Orchestration triggers | 1 | built (INT01 parent; not called from Flask) |
| Total OIC operations | 33 | 31 mapped for Flask writes, 1 OIC GET child, 1 parent orchestration |
| ORDS GET handlers kept | 34 | live |

See `VERSION 3.0/OIC-INTEGRATION-MAP.md` for the authoritative object list and `VERSION 3.0/OIC details/06-integration-map-revised.md` for operation-level contracts.

## Rejected / cancelled designs

- One generic OIC dispatcher with `method`/`path`/`query`/`body` switch cases.
- Phase A (OIC fronts ORDS for every call) and Phase B (OIC → DB wrappers for everything).
- One OIC integration per table/view/procedure; three role facades containing business switches.
- A seventh standalone GET integration for slot availability — it is a child, not a public service.
- A second attempt to finish an integration whose operations already exist (causes `ICS-18122`).

## Switch and rollback

- Stored `WRITE_BACKEND=ORDS` (default) — original Flask → ORDS writes; stored `OIC` — the same four Flask write functions call the OIC pass-through client.
- `GET/PATCH /api/system/super-admin/write-backend` is Super Admin only and requires exact-word + fresh password confirmation; ORDS stays authoritative so rollback works while OIC is down.
- Environment `WRITE_BACKEND` overrides the stored value and locks the UI; missing/invalid stored values fail closed to `ORDS`. Resolution happens once per request.
- Keep ORDS write handlers runnable at all times. Parity is covered by `tests/test_write_backend_switch.py` and `tests/test_oic_client.py` against a fake transport.

## Sequence

| Step | You do | I do | Exit criteria |
|---|---|---|---|
| 1 | ~~Create `QSPARK WRITE TRIGGER` + `QSPARK ORDS` connections~~ | Document names/URLs | **Done: 3 connections in project** |
| 2 | Build 6 pass-through integrations | Give operation-by-operation mapping and verify contracts | 31 wrappers invoked, endpoints recorded |
| 3 | Build `QSPARK_SLOTS_READ_V1` | Define ORDS request/response mapping | Slot list returned via OIC |
| 4 | Build `QSPARK_BOOKING_FLOW_V1` | Decide atomicity approach; wire scopes | End-to-end book with error bubbling |
| 5 | Give endpoint URLs | Implement switch, parity tests, flip writes | Identical responses both paths |

## Open items

- ~~Confirm IAM accepts OAuth `client_credentials` for the activated REST triggers under the consumer scope.~~ Resolved 26 Nov 2026: this IAM endpoint requires HTTP Basic client auth with `scope` in the form body; `src/services/oic.py` was updated and the token request was verified live. A direct OIC trigger and a full Flask→OIC business write (no-op profile save, `200`) were both verified on 26 Nov 2026.
- Atomic booking step in `INT01`: combined procedure vs saga compensation remains out of scope for Flask because hold+confirm together breaks the current frontend contract.
- Whether to retire standalone `QSPARK GET TRIGGER`.

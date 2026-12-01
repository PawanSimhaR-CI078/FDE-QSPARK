# Oracle DB — QSPARK — Pawan Simha R

Project: **QSPARK — Parking Management System**
Database: Oracle, schema `NOV_2026_BATCH` (shared by ~18 interns, so every query below filters on the strict prefix `QSPARK%`)
Access path: ORDS REST API (`qsparking.api.v3`), no direct SQL from the app
Owner: Pawan Simha R

> Prefix-only matching (`LIKE 'QSPARK%'`) is deliberate. `%QSPARK%` would also pull other interns' objects that merely mention the word.

---

## 1. Application dependency inventory

### 1.1 Declared direct dependencies — `requirements.txt` (11 entries)

| Package | Constraint |
|---|---|
| Flask | >=3.0.0 |
| Werkzeug | >=3.0.0 |
| Flask-WTF | >=1.2.0 |
| python-dotenv | >=1.0.0 |
| waitress | >=3.0.0 |
| qrcode[pil] | >=7.4.0 |
| Pillow | >=10.0.0 |
| pytest | >=8.0.0 |
| requests | >=2.31.0 |
| playwright | >=1.40.0 |
| axe-playwright-python | >=0.1.5 |

### 1.2 Actual installed set — `.venv` (`pip list`): 30 packages

29 excluding `pip` itself. Direct imports: Flask, Werkzeug, Flask-WTF, python-dotenv, waitress, qrcode, Pillow, pytest, requests, playwright, axe-playwright-python.

Transitive / indirect (installed but not declared): Jinja2, itsdangerous, click, blinker, MarkupSafe, WTForms, greenlet, pyee, python-slugify, text-unidecode, certifi, charset-normalizer, idna, urllib3, iniconfig, pluggy, packaging, colorama, pygments.

Notes:
- `python-docx==1.2.0` was installed but undeclared and unused; **uninstalled on 2026-11-19** (see `VERSION 3.0/CleanUp V2.md`).
- `qrcode` pulls `Pillow`; `axe-playwright-python` pulls Playwright + python-slugify.
- No Node/npm in the build: Tailwind is the standalone `.exe` in `tools/`.

Rebuild the inventory with:
```powershell
.\.venv\Scripts\python.exe -m pip list
```

---

## 2. Oracle schema objects (from `oracle/*.sql`)

### 2.1 Tables — 11 (`oracle/02_schema.sql`)

| # | Table |
|---|---|
| 1 | `QSPARK_USERS` |
| 2 | `QSPARK_FLOORS` |
| 3 | `QSPARK_VEHICLE_TYPES` |
| 4 | `QSPARK_CANCELLATION_RULES` |
| 5 | `QSPARK_PARKING_SLOTS` |
| 6 | `QSPARK_BOOKINGS` |
| 7 | `QSPARK_WALLET_TRANSACTIONS` |
| 8 | `QSPARK_BOOKING_EVENTS` |
| 9 | `QSPARK_AUDIT_LOGS` |
| 10 | `QSPARK_REVENUE_COLLECTIONS` |
| 11 | `QSPARK_SYSTEM_SETTINGS` |

### 2.2 Indexes — 20 (`oracle/02_schema.sql`)

`IDX_QSPARK_USERS_ROLE`, `IDX_QSPARK_USERS_STATUS`, `IDX_QSPARK_FLOORS_STATUS`, `IDX_QSPARK_VTYPES_ACTIVE`, `IDX_QSPARK_PS_FLOOR`, `IDX_QSPARK_PS_VTYPE`, `IDX_QSPARK_PS_STATUS`, `IDX_QSPARK_BOOKINGS_USER_STATUS`, `IDX_QSPARK_BOOKINGS_SLOT`, `IDX_QSPARK_BOOKINGS_STATUS`, `IDX_QSPARK_BOOKINGS_REFERENCE`, `IDX_QSPARK_CR_ACTIVE`, `IDX_QSPARK_WT_USER`, `IDX_QSPARK_WT_BOOKING`, `IDX_QSPARK_BE_BOOKING`, `IDX_QSPARK_AL_ENTITY`, `IDX_QSPARK_RC_BOOKING`, `IDX_QSPARK_SS_KEY` + the two PK/unique indexes created with the tables.

### 2.3 Package `QSPARK_API` (`oracle/05_package.sql`)

| Member | Kind |
|---|---|
| `hold_booking` | FUNCTION |
| `confirm_booking` | FUNCTION |
| `cancel_booking` | FUNCTION |
| `scan_qr` | FUNCTION |
| `adjust_wallet` | PROCEDURE |
| `get_system_status` | FUNCTION |
| `get_wallet_balance` | FUNCTION |

### 2.4 View

| View | File |
|---|---|
| `QSPARK_V_SLOTS_LIVE` | `oracle/07_view_slots_live.sql` |

### 2.5 Standalone PL/SQL helpers

`oracle/08a_ords_helpers.sql`
- `qspark_json(CLOB)`, `qspark_json(VARCHAR2)` — overloaded response writers
- `qspark_items(CLOB)`
- `qspark_err(NUMBER, VARCHAR2)`
- `qspark_audit(VARCHAR2, VARCHAR2, NUMBER, ...)`
- `qspark_ref(VARCHAR2) RETURN VARCHAR2`
- `qspark_num(VARCHAR2) RETURN NUMBER`
- `qspark_tpl(VARCHAR2, PLS_INTEGER)` — register ORDS template
- `qspark_h(VARCHAR2, VARCHAR2, CLOB)` — register ORDS handler

`oracle/08b_ords_reads.sql`
- `qspark_r_floors`, `qspark_r_vtypes`, `qspark_r_slots`, `qspark_r_users`, `qspark_r_rules`
- Analytics reads wired to procedures on 2026-11-19: `qspark_r_heatmap`, `qspark_r_overtime`, `qspark_r_overview`, `qspark_r_revenue` (all VALID)

`oracle/08c_ords_writes.sql`
- `qspark_wallet_txn` (FUNCTION), `qspark_sa_user` (FUNCTION), `qspark_system_online` (FUNCTION), `qspark_expire_holds` (PROCEDURE)

`oracle/08d_ords_auth.sql` and `oracle/08e_ords_page_access.sql`
- Create **no** standalone PL/SQL objects. They only register ORDS handlers through `qspark_h`, so they appear solely in `user_ords_templates` / `user_ords_handlers`.

---

## 3. Runnable inventory queries (prefix-strict)

Run connected as `NOV_2026_BATCH`.

### 3.1 Sanity — every QSPARK object
```sql
SELECT object_type, object_name, status, created, last_ddl_time
FROM   all_objects
WHERE  object_name LIKE 'QSPARK%'
ORDER  BY object_type, object_name;
```

### 3.2 Counts by type
```sql
SELECT object_type, COUNT(*) AS cnt
FROM   all_objects
WHERE  object_name LIKE 'QSPARK%'
GROUP  BY object_type
ORDER  BY object_type;
```

### 3.3 Tables
```sql
SELECT table_name, num_rows, last_analyzed
FROM   all_tables
WHERE  table_name LIKE 'QSPARK%'
ORDER  BY table_name;
```

### 3.4 Columns
```sql
SELECT table_name, column_id, column_name, data_type,
       data_length, data_precision, data_scale, nullable, data_default
FROM   all_tab_columns
WHERE  table_name LIKE 'QSPARK%'
ORDER  BY table_name, column_id;
```

### 3.5 Package members
```sql
SELECT object_name, procedure_name, subprogram_id, object_type
FROM   all_procedures
WHERE  object_name LIKE 'QSPARK%'
   OR  procedure_name LIKE 'QSPARK%'
ORDER  BY object_name, subprogram_id;
```

### 3.6 Standalone procedures and functions
```sql
SELECT object_type, object_name, status, created, last_ddl_time
FROM   all_objects
WHERE  object_type IN ('PROCEDURE','FUNCTION','PACKAGE','PACKAGE BODY')
AND    object_name LIKE 'QSPARK%'
ORDER  BY object_type, object_name;
```

### 3.7 Views (name and definition)
```sql
SELECT view_name, text_length
FROM   all_views
WHERE  view_name LIKE 'QSPARK%';

SELECT view_name, text
FROM   all_views
WHERE  view_name LIKE 'QSPARK%';
```

### 3.8 Argument signatures
```sql
SELECT object_name, package_name, subprogram_id, argument_name,
       position, data_type, in_out, default_value
FROM   all_arguments
WHERE  object_name LIKE 'QSPARK%'
   OR  package_name LIKE 'QSPARK%'
ORDER  BY package_name, object_name, subprogram_id, position;
```

### 3.9 ORDS modules, templates, handlers — connected as `NOV_2026_BATCH`
```sql
SELECT id, name, uri_prefix, status
FROM   user_ords_modules
WHERE  UPPER(name) LIKE 'QSPARK%' OR UPPER(uri_prefix) LIKE '%QSPARK%';

SELECT t.id, m.name AS module, t.uri_template, t.priority
FROM   user_ords_templates t
JOIN   user_ords_modules  m ON m.id = t.module_id
WHERE  UPPER(m.name) LIKE 'QSPARK%'
ORDER  BY t.uri_template;

SELECT h.id, m.name AS module, t.uri_template, h.method, h.source_type,
       h.mimes_allowed, h.source_head
FROM   user_ords_handlers h
JOIN   user_ords_modules  m ON m.id = h.module_id
LEFT   JOIN user_ords_templates t ON t.id = h.template_id
WHERE  UPPER(m.name) LIKE 'QSPARK%'
ORDER  BY t.uri_template, h.method;
```

### 3.10 Same ORDS queries from any DBA/shared login
```sql
SELECT id, parsing_schema, name, uri_prefix, status
FROM   all_ords_modules
WHERE  UPPER(parsing_schema) = 'NOV_2026_BATCH';

SELECT t.id, m.name AS module, t.uri_template, t.priority
FROM   all_ords_templates t
JOIN   all_ords_modules   m ON m.id = t.module_id
WHERE  UPPER(m.parsing_schema) = 'NOV_2026_BATCH'
ORDER  BY t.uri_template;

SELECT h.id, m.name AS module, t.uri_template, h.method, h.source_type
FROM   all_ords_handlers h
JOIN   all_ords_modules   m ON m.id = h.module_id
LEFT   JOIN all_ords_templates t ON t.id = h.template_id
WHERE  UPPER(m.parsing_schema) = 'NOV_2026_BATCH'
ORDER  BY t.uri_template, h.method;
```

### 3.11 Full source dump
```sql
SELECT name, type, line, text
FROM   all_source
WHERE  name LIKE 'QSPARK%'
ORDER  BY name, type, line;
```

---

## 4. ORDS API inventory — module `qsparking.api.v3`

- Module: `qsparking.api.v3`, `uri_prefix = /qsparking/api/v3/`, status **PUBLISHED**
- Verified live after cleanup (2026-11-19): **57 templates, 70 handlers** in this module. The 10 `probe8`–`probe17` debug templates/handlers were deleted.

### 4.1 Auth
| Method | URI template |
|---|---|
| POST | `api/auth/login` |
| GET | `api/auth/me` |
| PATCH | `api/auth/me` |

### 4.2 Customer — slots & bookings
| Method | URI template |
|---|---|
| GET | `api/slots/availability` |
| GET | `api/slots/floors` |
| GET | `api/slots/vehicle-types` |
| GET | `api/slots/:slot_id` |
| POST | `api/bookings/hold` |
| POST | `api/bookings/:ref/confirm` |
| POST | `api/bookings/:ref/cancel` |
| GET | `api/bookings/:ref` |
| GET | `api/bookings/my` |
| GET | `api/bookings/wallet/transactions/me` |
| POST | `api/qr/scan` |

### 4.3 Admin
| Method | URI template |
|---|---|
| GET | `api/admin/dashboard` |
| GET | `api/admin/bookings` |
| GET | `api/admin/slots` |
| GET | `api/admin/floors` |
| GET | `api/admin/vehicle-types` |
| GET | `api/admin/users` |
| POST | `api/admin/users` |
| GET | `api/admin/users/:user_id` |
| PUT | `api/admin/users/:user_id` |
| DELETE | `api/admin/users/:user_id` |
| GET | `api/admin/users/:user_id/wallet` |
| POST | `api/admin/users/:user_id/wallet-adjustments` |
| GET | `api/admin/cancellation-rules` |
| POST | `api/admin/cancellation-rules` |
| PUT | `api/admin/cancellation-rules/:rule_id` |
| DELETE | `api/admin/cancellation-rules/:rule_id` |
| GET | `api/admin/reports/occupancy` |
| GET | `api/admin/reports/revenue` |
| GET | `api/admin/reports/revenue-summary` |
| POST | `api/admin/qr/scan` |

### 4.4 Super Admin
| Method | URI template |
|---|---|
| GET | `api/super-admin/admins` |
| POST | `api/super-admin/admins` |
| GET | `api/super-admin/admins/:user_id` |
| PUT | `api/super-admin/admins/:user_id` |
| DELETE | `api/super-admin/admins/:user_id` |
| PATCH | `api/super-admin/admins/:user_id/status` |
| POST | `api/super-admin/floors` |
| PUT | `api/super-admin/floors/:floor_id` |
| DELETE | `api/super-admin/floors/:floor_id` |
| POST | `api/super-admin/floors/:floor_id/slots` |
| PUT | `api/super-admin/slots/:slot_id` |
| DELETE | `api/super-admin/slots/:slot_id` |
| POST | `api/super-admin/bookings/:ref/cancel` |
| GET | `api/super-admin/users/:user_id/wallet` |
| POST | `api/super-admin/users/:user_id/wallet-adjustments` |
| GET | `api/super-admin/analytics/overview` |
| GET | `api/super-admin/analytics/floor-heatmap` |
| GET | `api/super-admin/analytics/overtime` |
| GET | `api/super-admin/analytics/revenue` |

### 4.5 Legacy / compatibility aliases
The Python layer calls these; keep them working even though newer paths exist.

| Method | URI template |
|---|---|
| GET | `slots` |
| GET | `api/admin/master/floors` |
| PUT | `api/admin/master/floors/:floor_id` |
| GET | `api/admin/master/slots` |
| PUT | `api/admin/master/slots/:slot_id/status` |
| GET | `api/admin/master/users` |
| GET | `api/admin/master/vehicle-types` |
| GET | `api/admin/master/cancellation-rules` |
| GET | `api/admin/slots/:slot_id/control-status` *(PATCH exists below)* |
| PATCH | `api/admin/slots/:slot_id/control-status` |

### 4.6 System / settings
| Method | URI template |
|---|---|
| GET | `api/system/status` |
| GET | `api/system/page-access` |
| PATCH | `api/system/page-access` |
| GET | `api/system/super-admin/session` |
| PATCH | `api/system/super-admin/session` |
| PATCH | `api/system/super-admin/system/status` |

### 4.7 Root-level (pre-module-prefix) endpoints
| Method | URI template |
|---|---|
| GET | `health` |
| GET | `system-status` |

### 4.8 Debug handlers — deleted 2026-11-19
`probe8`–`probe17` (all `POST`) were bind-variable test handlers, not part of the product API. All 10 templates and handlers were deleted from `qsparking.api.v3`; see `VERSION 3.0/CleanUp V2.md`.

---

## 5. Findings & open items

1. ~~Debug probes registered~~ — **deleted 2026-11-19** (`probe8`–`probe17`, plus `qspark_probe`).
2. ~~Commented-out handlers~~ — **corrected**: `api/slots/floors`, `slots`, `api/bookings/my`, `api/admin/master/slots`, `api/super-admin/analytics/revenue` are live and used by the app; they were wrongly labelled as no-ops. `api/super-admin/analytics/revenue` was wired to `qspark_r_revenue` on 2026-11-19.
3. **Duplicate template names with different handler IDs exist** (e.g. two `api/super-admin/...` blocks around ids 22741/22742 and two `api/admin/users` templates). Confirm this is intended (methods split across ids) and not an accidental re-registration.
4. **`QSPARK_API` is redundant with the ORDS handlers.** The app calls ORDS handlers; the package is used by tests/scripts only. Decide whether to keep both or make the package call the same helpers.
5. ~~`python-docx` installed and undeclared~~ — **uninstalled 2026-11-19**.
6. Prefix filtering misses any QSPARK object not named `QSPARK_*` (for example a bare `WALLET_TXN`). The live output shows none, but the filter cannot prove it.
7. `user_ords_*` views are only readable when connected as `NOV_2026_BATCH`. From a shared login use the `all_ords_*` variant in §3.10.

---

## 6. Quick reference

| Item | Value |
|---|---|
| Schema | `NOV_2026_BATCH` |
| ORDS module | `qsparking.api.v3` |
| ORDS prefix | `/qsparking/api/v3/` |
| Module status | `PUBLISHED` |
| Tables | 11 |
| Indexes | 20 |
| Package | `QSPARK_API` (7 members) |
| Views | 1 (`QSPARK_V_SLOTS_LIVE`) |
| Standalone PL/SQL | 18 routines (13 procedures + 5 functions; `qspark_probe` dropped) |
| ORDS templates (module) | 57 |
| ORDS handlers (module) | 70 |
| Python packages installed | 30 (29 excl. `pip`) |

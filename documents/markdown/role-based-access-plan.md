# Role-Based Access Control — Implementation Plan

Super-Admin-controlled page visibility matrix for QSPARK. Server-enforced, nav-rendered,
audited, with an effective-access preview.

Status legend: `[ ]` planned · `[x]` done · `[!]` blocked on a manual step.

> **Plan snapshot.** The page-access matrix was completed and deployed; the current contract is in `markdown/api.md` and verification in `markdown/test-results.md`.

---

## 1. Scope

### In scope

- Page-level visibility for the 18 navigable pages, grouped by role.
- Server enforcement: a disabled page returns `error.html` 403 even on direct URL entry.
- Sidebar / mobile sidebar and the topbar wallet chip respect the same flags.
- Super Admin toggles only the CUSTOMER and ADMIN columns. SUPER_ADMIN is locked ON.
- Preview-as-Customer / Preview-as-Admin inside the matrix screen.
- Audit trail per changed page/role (who, old, new, when) + "last updated" line.
- Reset to defaults, clear-all per role, ≥1 landing page per role.

### Out of scope (deliberately)

| Excluded | Why |
|---|---|
| API-route gating | Endpoints are shared across pages (`/api/bookings/my`, `/api/slots/*`, `/api/wallet/transactions/me`). Gating them by page breaks working flows. Existing `require_role` / `require_admin` guards stay as the data boundary. |
| Action-level permissions (view vs create vs delete) | Deferred until someone actually needs it. Triples the switch count. |
| `Confirm /<ref>` gating | It has no nav entry and is reached from a live hold. Disabling it strands wallet funds on hold. Treated as an intra-flow step, not a page. |
| Dedicated audit-log viewer | Data is written to `QSPARK_AUDIT_LOGS`; reading it is a separate feature. |
| Real-time propagation across worker processes | Settings are cached with a 15-second TTL. Documented, accepted. |

---

## 2. Role and page inventory

### Roles (`QSPARK_USERS.role`)

| Role | Users (seed) | Toggleable |
|---|---|---|
| `SUPER_ADMIN` | 1 | No — locked ON |
| `ADMIN` | 4 | Yes |
| `CUSTOMER` | 46 | Yes |

### Page matrix (18 pages, 17 real switches)

| Group | Pages | CUSTOMER | ADMIN | SUPER_ADMIN |
|---|---|---|---|---|
| Parking | dashboard, booking, my-bookings, wallet, profile | toggle | toggle | locked ON |
| Operations | admin dashboard, bookings, QR scan, customers, slots, analytics, configuration | never | toggle | locked ON |
| Administration | SA dashboard, admins, infrastructure, analytics, system, **access** | never | never | locked ON |
| — | confirm `/<ref>` | not gated | not gated | not gated |

Switches: 5 (customer column) + 12 (admin column) = **17**. The remaining cells are fixed by the
existing `page(..., roles=...)` guard and render as inert "—" cells.

### Landing order (first enabled page wins)

```
booking → dashboard → bookings/my → wallet → profile
        → admin/dashboard → admin/bookings → admin/slots → admin/customers
        → admin/analytics → admin/master → admin/qr-scan
        → super-admin/dashboard → super-admin/access → ...
```

`/booking` stays first so today's post-login behaviour is unchanged unless it is disabled.

---

## 3. Storage

No new table. Rows in the existing `QSPARK_SYSTEM_SETTINGS`:

```
setting_key   = PAGE_ACCESS.<page_key>.<ROLE>      e.g. PAGE_ACCESS.wallet.CUSTOMER
setting_value = ON | OFF
```

- **Missing row means ON.** The feature ships inert; nothing changes until a Super Admin acts.
- `updated_by` / `updated_at` on the row drive the "last updated by / at" footer.
- Reset-to-defaults writes `ON` for all 17 pairs (does not delete rows, so audit history survives).
- Audit rows go to `QSPARK_AUDIT_LOGS` as `action_type='PAGE_ACCESS_CHANGE'`,
  `entity_type='system_settings'`, `old_values='PAGE_ACCESS.x.ROLE=ON'`, `new_values='…=OFF'`.

---

## 4. Enforcement model

```
browser ──> page()                          ← single funnel for all 18 routes
              ├── _current_user()           (ORDS api/auth/me, already exists)
              ├── role guard                (already exists)
              ├── rbac.can_access()         ← new: page visibility
              └── render_template(page_access=…)
                     └── base.html nav()    ← hides disabled links

Super Admin saves ──> PATCH /api/system/page-access
                        ├── Flask @require_role("SUPER_ADMIN")
                        ├── ORDS re-reads role from QSPARK_USERS (never trusts ?actor_role=)
                        ├── validate whole batch, then write, then audit, then COMMIT
                        └── rbac.invalidate()
```

Failure policy: **fail open**. If ORDS is unreachable, every page is allowed and a warning is
logged. Failing closed would turn an Oracle blip into a total lockout, and login already depends
on ORDS (`api/auth/me`), so nothing works in that state anyway.

Cache: module-level dict, 15-second TTL, explicitly invalidated after a successful save.
SUPER_ADMIN bypasses the lookup entirely (always allowed), so a broken cache can never lock the
Super Admin out.

---

## 5. Deliverables

| # | File | Purpose |
|---|---|---|
| 1 | `oracle/08e_ords_page_access.sql` (new) | `GET` + `PATCH api/system/page-access` |
| 2 | `src/core/rbac.py` (new) | page table, cached loader, `can_access`, `landing_path`, `invalidate` |
| 3 | `app.py` | `key=` on 18 routes, gate inside `page()`, landing redirects |
| 4 | `src/api/auth.py` | post-login redirect uses `landing_path()` |
| 5 | `src/api/system.py` | GET + PATCH proxies |
| 6 | `src/templates/base.html` | nav + wallet chip gating |
| 7 | `src/templates/error.html` | "Back" link no longer hardcodes `/dashboard` |
| 8 | `src/templates/super_admin_access.html` (new) | the matrix screen |
| 9 | `src/static/css/app.css` | `.switch` component (hand-written, no Tailwind rebuild) |
| 10 | `markdown/api.md`, `markdown/db.md` | route + key documentation |

---

## 6. Chunks and checklist

### Chunk 1 — ORDS handlers
- [x] Write `oracle/08e_ords_page_access.sql`.
- [x] Run it in SQL Developer against `qsparking.api.v3` (17 Nov 2026, three blocks completed).
- [x] Verified with direct `GET`/`PATCH` calls, including the spoofed-role case.

### Chunk 2 — RBAC core
- [x] `src/core/rbac.py`: page table, `load()`, `can_access()`, `page_access_map()`, `landing_path()`, `invalidate()`.
- [x] Fail-open + 15s TTL cache + explicit invalidation.

### Chunk 3 — Server enforcement
- [x] `page(..., key=...)` gate in `app.py`; keys on all 18 routes.
- [x] `/` and `/login` redirect through `landing_path()`.
- [x] Post-login redirect in `auth.py` through `landing_path()`.

### Chunk 4 — API proxies
- [x] `GET /api/system/page-access` (Super Admin only).
- [x] `PATCH /api/system/page-access` (Super Admin only, shape-validated, invalidates cache).

### Chunk 5 — Navigation gating
- [x] `nav()` macro hides disabled links (keyed by href, so `aria-current` is untouched).
- [x] Wallet chip hidden when `/wallet` is disabled.
- [x] `error.html` "Back" link points at `/`, which resolves to a live landing page.

### Chunk 6 — Access matrix screen
- [x] `super_admin_access.html`: 18 rows, 3 columns, 17 live switches, inert cells for fixed pairs.
- [x] Save / Reset / Clear-all-per-role / Preview-as controls.
- [x] Loading, validation, business and network error states.
- [x] `.switch` styling in `app.css` (no Tailwind rebuild required).

### Chunk 7 — Documentation
- [x] `markdown/api.md`: route contract, permissions, page-visibility notes.
- [x] `markdown/db.md`: `PAGE_ACCESS.*` key convention and audit records.

### Chunk 8 — Testing
- [x] `py_compile` every changed Python file.
- [x] `tools/check_page_access.py` — 34 assertions, all passing.
- [x] Live server: login as SUPER_ADMIN / ADMIN / CUSTOMER; every page renders.
- [x] Direct URL to a role-forbidden page returns 403.
- [x] Nav hides disabled links while Super Admin keeps every link.
- [x] PATCH validation: empty batch and incomplete change rejected with 400.
- [x] ORDS unreachable → fail open, no hang, nav still renders.

---

## 7. Verification results

### Automated self-check — `python tools/check_page_access.py`

```
34 checks, ALL CHECKS PASSED
```

Covers: default-on matrix, per-role denial, per-role independence, super-admin bypass,
unknown page keys, landing-order fallback, zero-page landing → None, fail-open on ORDS outage,
page count (18), switch count (17), 403 on a disabled page, nav hiding, wallet chip hiding,
`/` resolving to a live page, role guard on the matrix screen, 17 rendered switches, PATCH shape
validation.

### Live server smoke test (port 5055, real Oracle)

| Actor | Result |
|---|---|
| `pawan.simha` SUPER_ADMIN | dashboard, booking, wallet, admin/slots, super-admin/* all 200; matrix page renders 17 switches |
| `karan.tulsani` CUSTOMER | dashboard, booking, wallet, bookings/my, profile 200 · `/admin/slots` 403 · `/api/system/page-access` 403 |
| `vivek` ADMIN | admin/dashboard, admin/slots, admin/qr-scan, admin/master, wallet 200 · `/super-admin/access` 403 |

`GET /api/system/page-access` returned 503 (`deployed: false`) before `08e` was deployed; after the
first run it still failed open for non-Super-Admins because the handler rejected their read with a
body-level `code` inside HTTP 200. Both the handler and `rbac.load()` were fixed and the script
re-run.

### Real round trip (after deployment)

| Step | Result |
|---|---|
| ORDS `GET` as Super Admin | `{"items":[]}` |
| ORDS `PATCH` wallet OFF for CUSTOMER | `{"updated":1}` |
| ORDS `GET` after save | row present with `updated_by: Pawan Simha R` |
| ORDS `PATCH` role `SUPER_ADMIN` | `400 role must be CUSTOMER or ADMIN` |
| ORDS `PATCH` unknown page key | `400 unknown page_key for ADMIN: nonexistent` |
| ORDS `PATCH` admin page for CUSTOMER | `400 page_key not available to CUSTOMER` |
| ORDS `PATCH` all 5 customer pages OFF | `400 CUSTOMER must keep at least one enabled page`, nothing written |
| ORDS `PATCH` with user 5 claiming `actor_role=SUPER_ADMIN` | `403 Super Admin only` |
| CUSTOMER `/wallet` with wallet OFF | 403, "disabled for your role" |
| CUSTOMER dashboard with wallet OFF | 200, nav link and wallet chip both hidden |
| CUSTOMER `/` with wallet OFF | 302 → `/booking` |
| SA `PATCH` wallet ON through Flask | 200 `{"updated":1}` |
| CUSTOMER `/wallet` immediately after | 200 — cache invalidated, no 15s wait |
| Empty batch / `SUPER_ADMIN` role via Flask | 400 with readable messages |

### Bugs found and fixed during testing

| Bug | Fix |
|---|---|
| Super Admin sidebar rendered empty — `page_access_map()` applied the role-membership rule to SUPER_ADMIN, whose pages have no toggleable roles | short-circuit SUPER_ADMIN to "everything visible", matching the previous behaviour |
| `error.html` hardcoded `/dashboard`, giving a 403 loop once dashboard was disabled | link to `/`, which resolves through `landing_path()` |
| Post-login redirect hardcoded `/booking` | routed through `landing_path()` |

---

## 8. Known limits

1. TTL cache means another worker process may serve the old matrix for up to 15 seconds.
2. The matrix only takes effect after `oracle/08e_ords_page_access.sql` is run.
3. `PAGE_ACCESS.*` rows are readable by anyone with DB access; they are not secrets.
4. If `JSON_EXISTS`/`JSON_VALUE` over the change array misbehaves on the deployed Oracle version,
   the PATCH can be changed to one-key-per-request with no schema change.
5. The matrix is page visibility only. A disabled page does not revoke data access at the API layer.

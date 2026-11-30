# Post-login destination — short design

## Intent

After a successful sign-in, every user role (CUSTOMER, ADMIN, SUPER_ADMIN) must land on `/dashboard`, where the existing heading shows `Welcome back, <name>`. The user chose this explicitly over keeping role-specific landing pages.

## Goals

- One post-login destination for all roles: `/dashboard`.
- The shared login form (AJAX) and the server-side form fallback agree.
- Existing Operations and System dashboards stay reachable from navigation; only the landing target changes.

## Non-goals / anti-goals

- No change to role permissions, API authorization, wallet, booking, or ORDS data.
- No redesign of `/dashboard`; it already renders the requested greeting.
- No removal of `/admin/dashboard` or `/super-admin/dashboard`.

## Constraints

- The confirmed product spec currently says Admin and Super Admin have their own dashboards. The user's latest explicit choice overrides that landing behaviour; this document records the override.
- `rbac.landing_path()` also drives `/`, the already-signed-in `/login` redirect and the non-AJAX form fallback. Putting `dashboard` first keeps those redirects consistent. If Page Access has disabled Dashboard for a role, the server fallback skips it; the AJAX handler still navigates to `/dashboard` per the confirmed all-roles requirement, so that role will see the 403 page until Dashboard is re-enabled.
- The login page uses an AJAX form through `QS.post`; the server returns JSON for that path, so the client redirect must also be updated. The non-AJAX form POST must keep working when JavaScript is unavailable.

## Approaches

1. **Dashboard-first RBAC list + client redirect (chosen).** Put `dashboard` first in `rbac.LANDING`, change the login JS to always set `location.href = "/dashboard"`, and update browser-test expectations. This fixes both server and client paths in two small edits and keeps Page Access behaviour intact.
2. **Hardcode `/dashboard` everywhere.** Ignore RBAC entirely for post-login redirects. Rejected: it would send a user to a disabled page and weaken the Page Access feature.
3. **Keep role landings, add greeting to each dashboard.** Rejected by the user's explicit choice; it would not make every role navigate to `/dashboard`.

## Implementation shape

- `src/core/rbac.py`: `LANDING` starts with `dashboard`.
- `src/templates/login.html`: successful AJAX login navigates to `/dashboard` for every role.
- `tests/browser_support.py` and affected browser tests: all three roles expect `/dashboard`; add a focused regression that the login success redirect is role-independent and that `/dashboard` renders the greeting.
- Update `documents/markdown/api.md`, `frontend.md` and `test-results.md` with the new landing contract and real test results.

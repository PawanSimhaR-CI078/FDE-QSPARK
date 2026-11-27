# QSPARK responsive shell — design

## Intent
The mobile drawer now opens, but the authenticated pages still read as a shrunken desktop dashboard: no visible brand on a phone, no thumb-reachable primary navigation, tables that require sideways scrolling. Make a phone look and behave like a phone app while leaving the laptop layout intact.

## Goals
- Phone (<768px): logo + app name visible in topbar, 5 role-aware bottom tabs with **More** opening the full drawer, single-column content, tables stacked into labelled cards, safe-area padding, 44px targets.
- Tablet (768–1023px): drawer navigation, two-column grids, wrapping filters.
- Laptop (≥1024px): current sidebar + topbar, desktop collapse control, wide grids, tables.
- One Jinja shell and one stylesheet; no duplicated page templates, no new dependencies or build step.

## Non-goals / anti-goals
- No separate mobile site, no app install, no change to routes, auth, API or data.
- No role/permission change: sidebar and bottom tabs are cosmetic; server guards stay authoritative.
- No removal of the desktop sidebar collapse control (keep it desktop-only).

## Constraints
- Jinja2 + compiled Tailwind + `app.css`, vanilla JS via `base.html`, no Node.
- `base.html` owns layout; every authenticated page extends it.
- Existing tests: `test_browsers.py` (3 engines), `test_a11y.py` (axe), `test_mobile_nav.py`.

## Approaches
- **A (chosen):** adaptive shell — mobile topbar brand + role-aware bottom tabs + More drawer; CSS container-query table stacking with labels injected from `<thead>` by a small script in `base.html`. Desktop untouched.
- **B:** CSS-only reflow, no bottom tabs. Smaller but still reads as a resized dashboard.
- **C:** separate mobile templates. Rejected: duplicates 18 pages and splits the source of truth.

## Implementation outline
1. `base.html`: add `.topbar-brand` (logo + QSPARK), `.bottom-nav` with role/page-access aware items, wire all `[data-nav-open]` controls to the existing drawer, inject `data-label` on table cells from `<thead>`.
2. `app.css`: mobile-first shell rules — brand/tabs, `.has-bottom-nav` content padding, `@container` table stacking, wrap filters, safe-area insets; keep desktop sidebar rules.
3. Tests: extend `test_browsers.py` for brand visibility, tab presence/activation, More drawer, stacked tables at 375px and desktop table at 1440px; static guard for brand/tabs.
4. Docs: `frontend.md`, `test-results.md`; rebuild Tailwind only if a new utility is required (avoid).

User said “start” after the approach was proposed; that is treated as approval to proceed with A.

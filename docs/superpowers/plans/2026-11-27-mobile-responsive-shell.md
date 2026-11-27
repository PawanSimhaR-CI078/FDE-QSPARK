# QSPARK Responsive Shell Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give phones an app-like topbar brand and five role-aware bottom tabs while leaving the laptop shell unchanged, and stack wide tables into labelled cards on narrow screens.

**Architecture:** Keep the single `base.html` shell and `app.css`. Mobile-only markup is rendered there and hidden by breakpoint; JS reuses the existing drawer open/close functions for every `[data-nav-open]` control. Table labels are injected from each `<thead>` into `data-label` on `<td>` so CSS can stack rows without editing 18 page templates.

**Tech Stack:** Jinja2, compiled Tailwind CSS (no Node), hand-written `app.css`, vanilla JS, Playwright (Chromium/Firefox/WebKit), axe-core via `tests/test_a11y.py`.

**Spec:** `docs/superpowers/specs/2026-11-27-mobile-responsive-shell-design.md`

## Global Constraints

- One shell; do not duplicate page templates.
- No new dependency, no Node build step; Tailwind rebuild only if a new utility is needed.
- Server-side role checks stay authoritative; nav is cosmetic.
- Keep `#navToggle`, `#sidebar`, `#sidebarBackdrop`, `#sidebarClose` and their open/close behaviour.
- Desktop collapse control stays; hide it only below 1024px.
- `pages` respect `page_access` exactly like the sidebar (`page_access.get(href, True)`).

## Review Focus

- Phone at 320px with long breadcrumb: brand, menu and wallet pill must not cause horizontal scroll — Task 1 browser test asserts `scrollWidth <= clientWidth + 1` at 320/375.
- Page access disabled for a tabbed route: hidden tab must not be rendered — Task 1 static/browser test asserts `previewRole`/page-access hidden items are absent from `.bottom-nav` when disabled.
- Dynamically rendered table rows (JS after load): `data-label` must still be injected — Task 2 browser test waits for `/wallet` rows and asserts every `td` has a non-empty `::before` label.
- Screen readers on stacked tables: `<thead>` remains in the accessibility tree; labels are not duplicated as content — Task 2 `test_a11y.py` run plus assertion that `thead` is visually clipped, not `display:none`.
- Laptop at 1440px: bottom nav hidden, brand hidden, table still a real table — Task 1 and Task 2 desktop assertions.

---

### Task 1: Mobile brand and bottom navigation

**Files:**
- Modify: `src/templates/base.html` (topbar, bottom nav, drawer wiring)
- Modify: `src/static/css/app.css` (shell, brand, tabs, safe-area)
- Modify: `tests/test_mobile_nav.py`, `tests/test_browsers.py`

**Interfaces:**
- Consumes: existing `openNav()` / `closeNav(restoreFocus)` in `base.html`, `#navToggle`, `page_access`.
- Produces: `.topbar-brand`, `.bottom-nav`, `[data-nav-open]` (includes `#navToggle` and `#navMore`); `openNav()` sets `aria-expanded="true"` on all openers, `closeNav()` resets them.

- [ ] **Step 1: Write failing static guard**

In `tests/test_mobile_nav.py`, assert `base.html` contains `class="topbar-brand"`, `class="bottom-nav"`, `id="navMore"` and `data-nav-open`; assert `app.css` contains `.bottom-nav` and `.topbar-brand`.

- [ ] **Step 2: Run it to verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_mobile_nav.py -q -p no:cacheprovider`
Expected: FAIL on the new assertions.

- [ ] **Step 3: Implement the markup**

In `base.html`, inside the topbar's left group add `<a class="topbar-brand" href="<role landing>">` with the existing `logo-light.webp` and the text `QSPARK` (mobile only via CSS). After `</main>` and before the closing `.app-shell` div, add `<nav class="bottom-nav">` with five controls: four role-aware links plus a `<button id="navMore" data-nav-open>` labelled `More`. Add `data-nav-open` to `#navToggle`. Roles: CUSTOMER `/dashboard`, `/booking`, `/bookings/my`, `/wallet`; ADMIN `/admin/dashboard`, `/admin/bookings`, `/admin/qr-scan`, `/admin/customers`; SUPER_ADMIN `/super-admin/dashboard`, `/super-admin/admins`, `/super-admin/infrastructure`, `/super-admin/analytics`. Reuse the `nav()` macro guard `page_access.get(href, True)` for each link and set `aria-current="page"` on the active one.

- [ ] **Step 4: Implement CSS**

In `app.css`, add base rules `.topbar-brand { display:none; ... }` and `.bottom-nav { display:none; ... }`. Inside `@media (max-width: 767px)`, show them; give `.bottom-nav` `position:fixed; inset-inline:0; bottom:0; z-index:var(--z-topbar)`, a 56px minimum height, `padding-bottom: env(safe-area-inset-bottom)`, and `.page { padding-bottom: calc(5rem + env(safe-area-inset-bottom)) }`. Make tabs `flex:1`, `min-height:44px`, and show labels. Hide `.bottom-nav` and `.topbar-brand` at ≥1024px.

- [ ] **Step 5: Wire the drawer openers**

Replace the single `toggle.addEventListener('click', openNav)` with a query over `document.querySelectorAll('[data-nav-open]')`; `openNav()` and `closeNav()` set `aria-expanded` on every opener. `closeNav()` still restores focus to `#navToggle`.

- [ ] **Step 6: Write the browser test**

Add `test_mobile_brand_and_bottom_tabs` to `tests/test_browsers.py`, parametrized over `ENGINES`: sign in as `cust1` at 375px; assert `.topbar-brand` contains `QSPARK` and is visible, `.bottom-nav` has 5 controls, clicking `#navMore` adds `is-open` to `#sidebar`, and `document.documentElement.scrollWidth <= clientWidth + 1` at 320 and 375. Repeat at 1440px and assert `.bottom-nav` and `.topbar-brand` are hidden.

- [ ] **Step 7: Run tests and commit**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_mobile_nav.py tests/test_browsers.py -q -p no:cacheprovider`
Expected: PASS. Then `git add` those three source/test files and commit `feat: add mobile brand and bottom navigation`.

### Task 2: Stacked labelled tables on narrow screens

**Files:**
- Modify: `src/templates/base.html` (label injection script)
- Modify: `src/static/css/app.css` (container-query stacking)
- Modify: `tests/test_browsers.py`, `tests/test_a11y.py` (no source change needed if already green)

**Interfaces:**
- Consumes: `.table-wrap` present in all data templates; `<thead><tr><th>` header text.
- Produces: every `<td>` carries `data-label` equal to its column header; `@container (max-width: 560px)` stacks `.table` rows into cards.

- [ ] **Step 1: Write the failing browser test**

Add `test_mobile_tables_are_stacked_cards` to `tests/test_browsers.py` (all engines): sign in as `cust1`, go to `/wallet`, wait for a `tbody tr`, assert every `td` has a non-empty `getComputedStyle(td, '::before').content` and `getComputedStyle(td).display === 'block'` at 375px; set viewport 1440px and assert `getComputedStyle(table).display === 'table'`.

- [ ] **Step 2: Run it to verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k stacked`
Expected: FAIL (no `data-label`, no stacking).

- [ ] **Step 3: Inject labels in `base.html`**

Add a script inside the existing base `<script>` block: function `labelTables()` iterates `.table-wrap table`, maps each `thead th` text (trimmed) to its column index and sets `td.dataset.label` for every `tbody td`. Call it on DOMContentLoaded and keep it in sync with a `MutationObserver` on each `.table-wrap` (`childList: true, subtree: true`). Do not change any page template.

- [ ] **Step 4: Add container-query CSS**

Give `.table-wrap` `container-type:inline-size`. Inside `@container (max-width: 560px)`, set `table, thead, tbody, tr, th, td { display:block }`, visually clip `thead` (absolute position, 1px, clip-path, not `display:none`), give each `tbody tr` a bordered card style, show `td::before { content: attr(data-label); display:block; font-size:0.7rem; color:var(--muted) }`. Keep horizontal scroll as the fallback for engines without container queries.

- [ ] **Step 5: Run tests and commit**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_browsers.py tests/test_a11y.py -q -p no:cacheprovider`
Expected: PASS. Commit `feat: stack data tables into labelled cards on narrow screens`.

### Task 3: Documentation and full verification

**Files:**
- Modify: `documents/markdown/frontend.md`, `documents/markdown/test-results.md`

**Interfaces:** Consumes: results from Task 1 and Task 2.

- [ ] **Step 1: Update docs**

In `frontend.md`, describe the two shells (phone vs laptop), brand, role tabs, More drawer and stacked tables; state tested widths and that WebKit is not Safari. In `test-results.md`, append a section with the exact commands and results from Tasks 1–2 and the full suite.

- [ ] **Step 2: Run full suite**

Run: `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider`
Expected: PASS with no new failures.

- [ ] **Step 3: Commit**

Commit `docs: record responsive shell behaviour and test results`.

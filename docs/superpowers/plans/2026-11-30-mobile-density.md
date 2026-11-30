# Mobile Density Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove wasted vertical space on phone-sized Operations pages without changing desktop layout or table semantics.

**Architecture:** Shared CSS only. Keep the Jinja templates, `QS`/`QSUI`, `data-label` injection and responsive table container unchanged. Add Playwright assertions in the existing cross-engine suite for the measured regressions.

**Tech Stack:** Flask/Jinja2, vanilla CSS in `src/static/css/app.css`, Python Playwright (`tests/test_browsers.py`).

**Spec:** `docs/superpowers/specs/2026-11-30-mobile-density-design.md`

## Global Constraints

- Do not introduce Node/npm, React/Vue, CDN assets or inline hex colours in templates.
- Keep every control at least 44px tall on touch and at least 8px spacing between touch targets.
- Keep the visually hidden `<thead>`, `data-label` labels and keyboard-scrollable `.table-wrap`.
- Desktop table behaviour stays unchanged; `/admin/master` stays single-column at laptop widths.
- Rebuild Tailwind only if utility classes change (they will not).
- Report real commands/results; do not claim physical Safari/Chrome or camera results.

## Review Focus

- 320px `/admin/bookings` filter controls must not inherit a 140px column flex-basis → task 1 test.
- Stacked table cells must keep accessible labels after becoming a two-column grid → task 2 test.
- 320px KPI cards must fit two columns without clipped labels or page overflow → task 2 test.
- Touch target minimums and 8px gaps must survive compact spacing → task 2 test.
- 1440px tables must remain real tables with `thead` visible → task 2 existing test plus focused re-run.

---

### Task 1: Filter field height regression and fix

**Files:**
- Modify: `src/static/css/app.css:237-246`
- Test: `tests/test_browsers.py`

**Interfaces:**
- Consumes: existing `.card-header`, `.field`, `.input`, `.select` classes and `live_server`/`sign_in` fixtures.
- Produces: mobile filter controls ~40–56px high with form height <450px at 320px.

- [ ] **Step 1: Write the failing test**

Add `@pytest.mark.parametrize("engine", ENGINES)` test `test_mobile_card_header_filters_keep_control_height` in `tests/test_browsers.py`. At 320×812, sign in as `admin1`, open `/admin/bookings`, wait for `#filterForm`, and assert:
  - every `#filterForm .input, #filterForm .select` height is `<= 56`
  - every `.field` height is `<= 80`
  - `#filterForm` height is `< 450`
  - `document.documentElement.scrollWidth <= 320`

- [ ] **Step 2: Run test to verify it fails**

Run: `.\\.venv\\Scripts\\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k mobile_card_header_filters`
Expected: FAIL because inputs are 140px high and the form is ~726px.

- [ ] **Step 3: Fix the flex-basis leak in CSS**

In `@media (max-width: 599px)`, replace the descendant `.card-header .input, .card-header .select` rule with two scoped rules: direct `.card-header > .input, .card-header > .select` keep `min-width: 0 !important; flex: 1 1 140px`; `.card-header > form > .field` gets `min-width: 0; flex: 1 1 140px`. Do not apply `flex` to controls nested inside `.field`.

- [ ] **Step 4: Run test to verify it passes**

Run: `.\\.venv\\Scripts\\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k mobile_card_header_filters`
Expected: PASS on Chromium, Firefox and WebKit.

- [ ] **Step 5: Commit**

```bash
git add src/static/css/app.css tests/test_browsers.py
git commit -m "Fix mobile card-header filter height"
```

### Task 2: Compact stacked tables and KPI cards

**Files:**
- Modify: `src/static/css/app.css:248-260,333-339`
- Test: `tests/test_browsers.py`
- Update: `docs/markdown/frontend.md`, `documents/markdown/test-results.md`

**Interfaces:**
- Consumes: existing `.table-wrap`, `.table`, `.grid-stats`, `.stat`, `.card`, `.card-header`, `.card-body`.
- Produces: two-column stacked table rows and two-column KPI grids at 320px; unchanged desktop tables.

- [ ] **Step 1: Write the failing tests**

Add two Playwright tests in `tests/test_browsers.py`:
  - `test_mobile_stacked_tables_use_two_columns`: at 375px on `/wallet`, inject representative rows, assert last row `display == "grid"`, `gridTemplateColumns` has two tracks, cell labels exist, and row height is `< 6 * 46` for a six-cell row.
  - `test_mobile_stats_use_two_columns`: at 320px on `/admin/dashboard`, assert `.grid-stats` `gridTemplateColumns` has two tracks, `scrollWidth <= 320`, and every `.stat` height `<= 110`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `.\\.venv\\Scripts\\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k "mobile_stacked_tables_use_two_columns or mobile_stats_use_two_columns"`
Expected: FAIL (`tr` is `block`; `.grid-stats` has one 288px track).

- [ ] **Step 3: Implement shared CSS compaction**

In `@container (max-width: 560px)`, set `.table tbody tr` to a two-column grid with `minmax(0, 1fr)` tracks, keep its border/card styling, and keep `.table td` block-level so `::before` labels still render. In `@media (max-width: 599px)`, set `.grid-stats` to `repeat(auto-fit, minmax(min(130px, 100%), 1fr))` and reduce `.card-header`/`.card-body` padding to about `0.75rem`, `.stat` padding to about `0.75rem`, while preserving 44px controls and 8px gaps.

- [ ] **Step 4: Run focused and regression tests**

Run: `.\\.venv\\Scripts\\python.exe -m pytest tests/test_browsers.py -q -p no:cacheprovider -k "mobile_card_header_filters or mobile_stacked_tables_use_two_columns or mobile_stats_use_two_columns or mobile_tables_are_stacked_cards"`
Expected: PASS, including the existing stacked-label and desktop-table test on all three engines.

- [ ] **Step 5: Run full suite**

Run: `.\\.venv\\Scripts\\python.exe -m pytest -q -p no:cacheprovider`
Expected: PASS.

- [ ] **Step 6: Update docs and commit**

Record root cause, CSS changes and real results in `documents/markdown/frontend.md` and `documents/markdown/test-results.md`.

```bash
git add src/static/css/app.css tests/test_browsers.py documents/markdown/frontend.md documents/markdown/test-results.md
git commit -m "Compact mobile tables and KPI cards"
```

# Mobile density pass — design (30 Nov 2026)

## Problem

At 320px, Operations pages waste vertical space:

- `/admin/bookings`: filter inputs inside `.card-header` are 140px tall (`.field` is a column flex container, so the mobile `flex: 1 1 140px` rule on `.input/.select` becomes a height basis). The card header is 759px and the filter form 726px.
- Stacked tables render one label+value block per cell. Each cell is ~53px, so a 9-column booking row becomes ~477px tall.
- `.grid-stats` falls to one 288px-wide column at 320px, making seven KPI cards ~757px tall.
- Card padding and header spacing are sized for desktop, adding more vertical gaps on phones.

## Scope (approved: global compact pass)

Change shared CSS only, no template/JS/API changes:

1. Scope the narrow-screen flex sizing rule to the flex items it was meant for: direct `.input`/`.select` children of `.card-header` and their `.field` wrappers. Remove the height leak into nested controls.
2. In the existing `@container (max-width: 560px)` stacked-table block, lay each row out as a two-column grid of label/value cells; keep the visually hidden `<thead>`, `data-label`, borders, and keyboard-scrollable wrapper unchanged.
3. At `<=599px`, reduce `.grid-stats` minimum track to ~130px so 320px screens get two KPI columns, and tighten card/header/body padding modestly while keeping >=44px touch targets and >=8px gaps.

## Non-goals

- No physical iPhone Safari / Android Chrome claims; WebKit emulation does not count.
- No camera QR or wallet behaviour changes.
- No per-page bespoke layouts or new components.
- No changes to desktop table behaviour (the Configuration page stays one full-width column).

## Acceptance

- 320px `/admin/bookings`: filter inputs/selects are 40–56px high, form height < 450px, no horizontal overflow.
- 320px stacked table rows are materially shorter than 53px per cell on average; labels remain visible and `<thead>` remains in the accessibility tree.
- 320px dashboards show two KPI columns where their content fits; no clipped text.
- Existing browser, a11y, e2e and full pytest suites stay green.
- `documents/markdown/frontend.md` and `test-results.md` record the root cause, fix and real results.

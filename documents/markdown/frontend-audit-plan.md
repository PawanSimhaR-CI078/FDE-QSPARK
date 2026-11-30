# Frontend audit — findings and fix plan

Status: approved. All four chunks implemented; the `Login.webp` background follow-up is also complete, including signed-in pages. Results are in `documents/markdown/test-results.md`.

## Evidence base

Three parallel audits were completed: static template/CSS/JS review, runtime Chromium audit (150 page loads at 320/375/768/1024/1440 with coarse-pointer emulation), and standards/test-gap review. Existing suites were also run: `test_browsers.py` 24 passed, `test_a11y.py` 3 passed, `test_e2e.py` 7 passed. `tests/test_frontend.py` and `tests/test_frontend_wiring.py` do not exist in this checkout; their stale documentation claims were removed.

Physical iPhone Safari, Android Chrome, real camera, real wallet movement, and real ORDS data were not exercised. WebKit is not Safari.

## Chunk 1 — Security and data correctness (do first)

| Finding | Location | Fix |
|---|---|---|
| `qr_base64` injected unescaped into an `innerHTML` `src` attribute | `src/templates/dashboard.html:136` | `U.esc(res.qr_base64)` |
| String IDs injected unescaped into HTML attributes | `booking.html:235`, `admin_slots.html:72,103`, `super_admin_infrastructure.html:100` | `U.esc(...)` or `Number(...)` |
| Revenue “Grand total” suppressed by `\|\|` precedence when rows exist | `admin_analytics.html:159-161` | concatenate the total, not `\|\|` |
| Missing `by_vehicle_type` crashes the revenue charts and skips the daily chart | `super_admin_analytics.html:230-231` | use a single defaulted array for bars, donut and total |
| Vehicle-type options duplicated on every Refresh | `admin_slots.html:74-80` | rebuild the select contents each load |
| Slot-grid request has no catch; stale slots remain after a 502 | `admin_slots.html:84-89` | catch, render an explicit error state, toast |
| Mojibake placeholders (`â€”`, `Loadingâ€¦`) | `admin_dashboard.html:17-23,37,48` | replace with `—` and `Loading…` |
| Double-escaped error message | `super_admin_system.html:244` | pass `err.message` directly to `U.emptyRow()` |
| Heatmap slot buttons look clickable but have no handler | `admin_analytics.html:216`, `super_admin_analytics.html:379` | render as non-interactive `<span>` with `role="img"` and an accessible label |
| Orphan `super_admin_data.html` page: template exists, no route/RBAC/nav entry; only stale docs reference it | `api.md:419`, `src/templates/super_admin_data.html` | remove the stale template and doc references (not in confirmed spec) |

Tests: one mocked-response test per rendering bug, plus a static assertion that no `qr_base64`/ID interpolation reaches `innerHTML` unescaped.

## Chunk 2 — Touch targets, spacing and overflow

Runtime measurements showed 30px row buttons with 0px gaps, 38px default buttons, 38×22px permission switches, 40–41px date filters, 6px slot-grid gaps, and an off-screen tooltip flip at 320px.

- `src/static/css/app.css:233-235`: extend the coarse-pointer block to `.btn, .btn-sm, .input, .select { min-height: 44px; }` and enlarge the switch hit area with a pseudo-element.
- Action cells in `my_bookings.html`, `admin_customers.html`, `admin_master.html`, `admin_slots.html`, `super_admin_infrastructure.html`: use `flex flex-wrap justify-end gap-2`; drop `whitespace-nowrap` where it blocks wrapping.
- `wallet.html:38`: remove the hardcoded `height:32px` on date filters.
- `admin_slots.html:137-143`: clamp tooltip `x/y` to the viewport after the flip.
- `.slot-grid`: `gap: 8px`.
- `profile.html:60`: `overflow-wrap: anywhere` for long email values.
- Parametrize the mobile-nav test across Customer, Admin and Super Admin roles.

Tests: coarse-pointer Playwright check for ≥44px targets, ≥8px gaps, tooltip rect inside viewport, and zero document overflow at 320px.

## Chunk 3 — Error/empty states and test coverage

- Add explicit component-level error states in the `catch` blocks of `dashboard.html`, `admin_dashboard.html`, `admin_master.html`, `profile.html`, `super_admin_dashboard.html`; `admin_dashboard.html:126-129` must clear both tables.
- Seed realistic rows and forced 4xx/5xx responses in `tests/browser_support.py` so populated tables, badges, business errors and network failures are actually rendered in `test_browsers.py`/`test_e2e.py`.
- Open dynamic dialogs before `axe.run()` in `test_a11y.py`.
- Parametrize the booking-slider geometry/keyboard tests over Chromium, Firefox and WebKit.
- Add a minimal Playwright test for the step-up dialog Enter-submit path.

## Chunk 4 — Design tokens, dead code and documentation

- Move the 62 inline hex literals in templates into `app.css` classes/tokens; remove the inline login gradient.
- Delete dead classes `flex-shrink-1` (`admin_slots.html:130`) and `nav-ctrl-clock` (`base.html:94`), or give them a real CSS rule.
- Restore minimal replacement suites for `test_frontend.py` / `test_frontend_wiring.py`, or remove their claims from `AGENTS.md`, `documents/markdown/frontend.md` and `documents/markdown/test-results.md`.
- Correct stale E2E and page-inventory claims in `documents/markdown/test-results.md` and `documents/markdown/api.md`.
- Follow-up (30 Nov 2026): replaced the login gradient with `images/Login.webp` in `.login-page`, added a preload in `login.html`, switched the status line to `.login-status`, and applied the same image with a light overlay to every signed-in page through `body.app-page`.

## Approaches

1. **All chunks (recommended):** fix correctness/security, touch/overflow, error states, and tokens/docs in one sequence with a focused test per chunk, then run the full suite and rebuild Tailwind if utility classes change.
2. **Chunks 1–2 only:** ship the user-visible correctness and phone fixes; leave error-state, test and token cleanup for a later pass.
3. **Plan only:** keep this document as the agreed backlog and make no code changes yet.

## Out of scope

Real payment gateway, physical-device sign-off, real QR camera verification, CEH wiring (awaiting A/B/C decision), and OIC INT01 fault-handler changes (awaiting user console work).

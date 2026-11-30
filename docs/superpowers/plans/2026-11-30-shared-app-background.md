# Plan: shared authenticated-page background

## Spec

`docs/superpowers/specs/2026-11-30-shared-app-background-design.md`

Use `Login.webp` behind `/login` and every page rendered after sign-in. The user removed `Login.png`; no reference to it may remain.

## Global constraints

- No new dependencies, no Node build, no Tailwind rebuild.
- Keep login and landing page seams intact; only authenticated pages get the new body treatment.
- Keep text readable with a light `var(--canvas)` overlay.
- Use fake-ORDS browser tests only; no real ORDS, database writes, or production credentials.
- Do not commit or push; the user did not ask for either.

## Seam under test

Public rendered seam: browser computed style and static asset response on `/login` and a signed-in dashboard. This catches a missing asset, wrong body class, or overlay/attachment regression. It does not test every authenticated route individually; all of them inherit `base.html`.

## Interfaces

- `base.html` body class → `app.css` `body.app-page` rule.
- `login.html` preload → `src/static/images/Login.webp`.
- Docs and test notes → new WebP filename.

No conflicting interfaces found: the body class is new, the CSS selector is new, and the asset replacement is one-to-one.

## Task 1 — regression test, implementation, docs

### Steps

1. Add one Playwright regression test to `tests/test_frontend_audit.py` asserting:
   - `/login` computed `.login-page` background image contains `Login.webp`.
   - after `sign_in(page, url, "cust1")`, `body` has class `app-page`; computed body background image contains both the overlay and `Login.webp`; desktop attachment is `fixed`.
   - `GET /static/images/Login.webp` returns 200.
2. Run `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py -q --tb=line -p no:cacheprovider`. Expected: fail before implementation because `Login.webp` is not referenced in CSS or the body has no `app-page` class.
3. Change `src/templates/base.html` so the body gets `app-page` when `current_user` is truthy.
4. Change `src/static/css/app.css` so `.login-page` uses `Login.webp` and add the scoped `body.app-page` rule with overlay, `cover`, centered position, `fixed` attachment, plus `scroll` under 768px.
5. Change `src/templates/login.html` preload to `Login.webp`.
6. Replace stale `Login.png` references in `documents/markdown/frontend.md`, `documents/markdown/frontend-audit-plan.md`, and `documents/markdown/test-results.md`; add the new computed-style result to `test-results.md`.
7. Run the focused test again. Expected: pass.
8. Run `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py tests/test_a11y.py tests/test_e2e.py -q --tb=line -p no:cacheprovider`. Expected: pass.

### Completion contract

The focused test was seen RED then GREEN; the focused browser/a11y/E2E run passed; docs match the implementation; no `Login.png` reference remains outside historical prose that has been updated.

## Final review

Review the diff from `00077de7d76c8dc364891c759a97432962a25617` to HEAD against the spec and plan. Focus on: authenticated page coverage, mobile attachment override, contrast of the overlay, stale WebP/PNG references, and test reliability.

# Shared authenticated-page background

## Intent

Use `src/static/images/Login.webp` behind every page a signed-in user interacts with, not only `/login`. The user removed `Login.png` and supplied the WebP file, so all references must move to it.

## Goals

- Keep the same image on `/login` and all authenticated pages.
- Keep text readable over the image.
- Preserve the existing landing-page and error-page behaviour where possible.

## Non-goals

- No new image variants or `image-set()` work. One WebP source exists; WebP is supported by the project's browser targets.
- No Tailwind rebuild and no JavaScript changes.
- No changes to page layouts or component colours.

## Constraints

- `body` currently uses `background: var(--canvas)`.
- `body.landing-page` already overrides the background to `var(--surface)`.
- `.app-shell` renders only when `current_user` is present.
- Login markup uses a `.login-page` div and preloads the background image.
- `Login.webp` is 6001x4000, 72,718 bytes; the removed PNG was 366,291 bytes with the same mean colour.

## Approaches considered

1. Put the image on `body` globally. One rule, but login and landing pages inherit it unintentionally and the translucent topbar loses contrast.
2. Add an `app-page` class to `body` only when `current_user` is present, then style that class. Login and landing stay unchanged; the overlay is scoped to authenticated pages.
3. Add a fixed `::before` layer. This needs stacking-context management and adds no benefit over option 2.

Approach 2 was chosen. The user approved proceeding without further questions.

## Design

- `src/templates/base.html`: add `app-page` to the body class when `current_user` is truthy.
- `src/static/css/app.css`: point `.login-page` at `Login.webp`; add a `body.app-page` rule with `Login.webp`, `background-size: cover`, `background-position: center`, and a light canvas-coloured gradient overlay. Use `background-attachment: fixed` on wide viewports and `scroll` below 768px to avoid mobile repaint cost.
- `src/templates/login.html`: preload `Login.webp` instead of the removed PNG.
- Documentation and verification notes: replace `Login.png` references with `Login.webp` and record the new computed-style result.

## Verification

- Restart the app on `127.0.0.1:5000` because the dev server has no reloader.
- Check `/login` and an authenticated page with Playwright: computed background URL, overlay, attachment, image response `200`, and no page errors.
- Run focused frontend/a11y/E2E tests, then the full suite.
- Report real results only.

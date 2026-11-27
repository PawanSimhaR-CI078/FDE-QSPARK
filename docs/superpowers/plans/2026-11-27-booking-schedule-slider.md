# Plan — Step 4 dual-handle schedule slider

## Task 1: Write failing tests
- `tests/test_booking_slider.py`: static guards for Step 4 markup (entry/exit inputs, two native ranges, read-only duration, no old dropdown) and slider CSS (track, fill, ticks, focus states).
- Playwright (chromium): time inputs snap to 30 minutes, duration + summary update, Review shows entry/exit/duration, keyboard arrow moves one handle, handles clamp without crossing, today rejects past entry, 390px viewport has no horizontal overflow.
- Verify RED.

## Task 2: Implement Step 4
- `src/templates/booking.html` Step 4 only: replace `#startTime` + `#durationHours` with `#entryTime`, `#exitTime`, `#durationLabel` and two overlaid native ranges (`#entryRange`, `#exitRange`, min 300 / max 1380 / step 30).
- One sync path: inputs and ranges write the same state; `currentWindow()` derives start/end from date + entry/exit; `isoLocal()` payload and hold/confirm/QR code unchanged.
- Clamp entry ≤ exit−30 and exit ≥ entry+30; clamp today's entry to next half-hour; regenerate ticks every 30 min and labels every 2 h.
- Replace `state.duration` hours display with formatted hours/minutes; keep existing `hourly_rate` estimate and server recalculation.
- Verify GREEN.

## Task 3: Document and verify
- `src/static/css/app.css`: slider-local purple tokens, track/fill/ticks/bubbles/scale, hover/focus/active/disabled, phone stacking.
- Update `documents/markdown/frontend.md`, `documents/markdown/test-results.md`, `documents/markdown/open-questions.md` (30-minute step).
- Run focused tests then full suite; commit and push.

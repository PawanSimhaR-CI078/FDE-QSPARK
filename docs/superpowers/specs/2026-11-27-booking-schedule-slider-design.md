# QSPARK Step 4 schedule — dual-handle time slider design

## Intent
Replace the Step 4 start-time input and duration dropdown with a visual entry/exit range selector, keeping the booking API contract and every downstream step unchanged.

## Approved scope
- Only `booking.html` Step 4 markup/JS and `app.css` slider styles; no backend, schema, wallet, QR or scan changes.
- Window 05:00–23:00, 15-minute steps (changed 28 Nov 2026), same-day, non-zero interval; today rejects past entry times.
- Date + entry + exit + read-only duration above a full-width slider; summary below stays and updates live.
- Fare estimate keeps the existing page calculation from `hourly_rate`; the server still recalculates at confirm.
- Purple used only as slider-local tokens so QSPARK blue tokens stay untouched.
- Payload stays `{slot_id, vehicle_number, vehicle_format, booked_from, booked_until}`; duration is derived from entry/exit.

## Approaches
- **A (chosen):** two overlaid native `<input type="range">` elements with styled thumbs, custom track/fill/ticks, and JS syncing them with two `<input type="time" step="1800">`. Native keyboard/touch/a11y is retained; no dependency or build step.
- **B:** custom `role="slider"` divs with pointer handlers. More visual control but reimplements keyboard and touch behaviour and is easier to break across engines.
- **C:** third-party dual-range library. Rejected: no Node/npm in this repo and no new dependency needed.

## Design details
- Values are minutes from midnight (`300`–`1380`, step `30`); inputs show 12-hour labels, review/API keep existing `HH:MM`/local ISO forms.
- Entry and exit inputs plus handles write through one sync function: entry ≤ exit − 30, exit ≥ entry + 30, no crossing.
- Ticks every 15 minutes; larger labels every 2 hours (05:00 AM … 11:00 PM); time labels above each handle track the handle position.
- Validation runs on date change, input change, handle change and before Review/Confirm; errors replace the current generic message.
- Responsive: four fields wrap on phones, slider stays full width, thumbs ≥24px with 44px input row height, no horizontal overflow.

## Left to the implementer
Test order, exact CSS property values, and commit split, subject to the project's TDD and documentation rules.

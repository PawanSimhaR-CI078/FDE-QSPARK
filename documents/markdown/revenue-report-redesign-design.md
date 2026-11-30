# Revenue Collection Report — Professional Redesign Design (30 Nov 2026)

## Scope

Presentation-only change. No Oracle schema, ORDS handler, wallet, booking or revenue calculation changes. ORDS reads stay exactly as they are; every figure continues to come from the same date-filtered ORDS responses.

Decisions confirmed with the human partner:
- PDF: pure-Python ReportLab renderer fed from the **same** data builder as the DOCX. No DOCX→PDF conversion, no Word COM or LibreOffice dependency in production.
- Font: bundle Inter TTF files; both renderers use them, with a sans-serif fallback in Word.
- Status gap: add a residual `OTHER` row (`total - sum(fetched statuses)`), no extra ORDS call.
- Header assets: `logo-dark.webp` stays at its natural aspect in the navy band; `Login.webp` supplies a full-width decorative wave band immediately below it. Cropping preserves aspect ratio, and no text is placed over the wave.

## Data layer (one shared builder)

Extract the current ORDS fetch/parse/metric code from `generate_revenue_report` into `build_revenue_report_data(date_from, date_to, actor_user_id, actor_role, generated_by, client)` in `src/services/report_generator.py`. It returns one plain dict (dates, generated metadata, money strings, all table row lists, insight values, chart pixel data). Both renderers consume that dict. No money is recomputed per format.

Data corrections supported by the actual ORDS handlers/responses:
1. **Status table** — real data has `EXPIRED=2`; the four fetched statuses sum to 59 of 61. Add `Other statuses` = `total - (COMPLETED+CANCELLED+HELD+CONFIRMED)`. No new ORDS call; all datasets reconcile.
2. **Floor table** — `floor_revenue.booking_count` is `COUNT(DISTINCT booking_id)` among bookings **with collections created in the range**, while total bookings is keyed on `booked_from` and the per-floor counts can legitimately differ. Relabel the column `Bookings with collections` and add a one-line basis note. Do not alter the value.
3. **Vehicle table** — `api/super-admin/analytics/revenue.by_vehicle_type` returns only `type_name` and `amount`. The current `Collections` and `Gross amount` columns are the same field twice. Replace them with one `Collected amount` column plus the existing booking count from `api/admin/bookings` (same `booked_from` basis). No invented values.
4. Empty datasets keep the existing `No data` / `N/A` fallbacks.
5. Live ORDS is mutable: an earlier snapshot showed `61` bookings and `₹7,669.57 - ₹225.00 = ₹7,444.57`; the final regeneration showed `62` bookings and `₹10,807.07 - ₹225.00 = ₹10,582.07` after one `₹47.50` booking charge and one `₹3,090.00` overtime collection were added. The builder always reconciles the current responses; no historical figure is hardcoded.

## Layout

Two balanced pages for normal data; a third page only when dynamic rows overflow. One `w:pageBreakBefore` on the page-2 heading separates overview from analytics; no standalone break paragraph, blank page or forced break before insights or observations.

**Page 1 — Revenue overview:** a full-width (PDF) / margin-width (DOCX) `#0F172A` band matching the parking-pass header, with the light `logo-dark.webp`, white title, period and generated metadata on every page. A full-width crop of `Login.webp` (`y=70%–82.5%`, ~12:1) sits directly below as the red/navy wave accent; text never overlaps it. The body stays white/pale blue. Four KPI cards (gross, refunds, net, completed bookings) with labels above large accent figures. Booking-status table (including the residual row), collections-by-type table, executive-summary card with the gross-minus-refunds reconciliation line, and the one-line `basis_note`.

**Page 2 — Revenue analytics:** floor-wise table, vehicle-type table, large daily revenue chart (full text width), four insight cards (highest collection day, highest net floor, most-used vehicle, highest floor contribution), short observations.

Tables: QSPARK-blue header fill with white text, pale alternating rows, right-aligned money, consistent padding, no heavy grid. Headings dark navy, body dark gray, white/pale-blue surfaces. Currency `₹#,##0.00` throughout.

## PDF implementation

- `reportlab>=4.0.0` in `requirements.txt`.
- Bundle `Inter-Regular.ttf` and `Inter-SemiBold.ttf` under `src/static/fonts/`; register both with ReportLab. DOCX styles request `Inter` with a sans-serif fallback.
- Add `GET /api/admin/reports/revenue-download.pdf` next to the existing DOCX endpoint, `@require_role("SUPER_ADMIN")`, same `parse_report_dates`, same actor context, identical builder call. Returns PDF MIME with `attachment; filename=QSPARK_Revenue_Report_<from>_to_<to>.pdf`. Builder/render errors return JSON `502`, never a partial PDF.
- Footer page numbers: DOCX `PAGE`/`NUMPAGES` fields; PDF canvas `Page X of Y`.
- Browser: add a `Download PDF` button beside `Download Word (.docx)`; the existing `data-download` handler already forwards `query()` and reads `Content-Disposition`, so no new JS logic is needed beyond the button and label change.

## Files

Create/modify: `src/services/report_generator.py`, `src/templates/revenue_report_template.docx`, `tools/build_revenue_report_template.py`, `src/api/reports.py`, `src/templates/super_admin_analytics.html`, `requirements.txt`, `src/static/fonts/Inter-*.ttf`, `documents/markdown/api.md`, `documents/markdown/revenue-report.md`, `documents/markdown/test-results.md`, `tests/test_revenue_report.py`, `tests/test_frontend_audit.py`. Add new sample DOCX/PDF under `documents/samples/acceptance/`.

## Verification

- Focused report + frontend tests, then full suite.
- Real ORDS DOCX and PDF for `2026-11-01`–`2026-11-30`; assert byte-identical underlying data/calculations by generating both from one builder result.
- Render every page of both formats; capture screenshots; check logo, charts, tables, currency, page numbers, and two-page balance. Empty-data report stays valid.
- Browser click both buttons; verify status codes, filenames and Super Admin-only access.

## Out of scope

No PDF generation from uploaded/arbitrary DOCX, no new financial endpoints, no schema/ORDS changes, no third page forced by design, no label change beyond the two download buttons and corrected table headings.

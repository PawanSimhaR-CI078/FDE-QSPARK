# Revenue Collection Report (DOCX and PDF)

## Scope

Super Admin Analytics offers **Download Word (.docx)** and **Download PDF** buttons next to the existing CSV downloads. Both call an endpoint backed by the same `build_revenue_report_data()` result, rendered from live ORDS data into a two-page report. The backend is the only place that calculates financial figures.

Approved redesign: `documents/markdown/revenue-report-redesign-design.md`; original plan: `documents/markdown/revenue-report-implementation-plan.md`.

## Endpoint

`GET /api/admin/reports/revenue-download?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD`
`GET /api/admin/reports/revenue-download.pdf?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD`

- Role: `SUPER_ADMIN` only.
- Defaults: first day of the current month to today.
- Invalid format or `date_from > date_to` → `400`.
- ORDS failure or PDF renderer failure → `502`; no partial file is returned.
- DOCX response: `application/vnd.openxmlformats-officedocument.wordprocessingml.document` attachment named `QSPARK_Revenue_Report_<from>_to_<to>.docx`.
- PDF response: `application/pdf` attachment named `QSPARK_Revenue_Report_<from>_to_<to>.pdf`, rendered locally with ReportLab and bundled Inter fonts (no external converter).

The frontend uses `QS.download`, derives the filename from `Content-Disposition`, and sets `aria-busy` while the request is in flight. All date inputs are passed through the same `query()` helper used by the existing analytics charts.

## Data sources

Every ORDS call receives the same `date_from` / `date_to` and actor parameters. No wallet-history API is called.

| Path | Used for |
|---|---|
| `api/admin/reports/revenue` | Floor gross, floor net, distinct booking count per floor |
| `api/admin/reports/revenue-summary` | Gross collections, refund reversals, collection-type counts |
| `api/super-admin/analytics/overview` | Page context only; its unfiltered `completed_bookings` is never used |
| `api/super-admin/analytics/revenue` | Daily collection activity, vehicle-type collection activity |
| `api/admin/bookings` | Date-filtered booking totals, status counts, vehicle-type usage |

## Metric definitions

- **Gross collections** = `BOOKING_CHARGE + OVERTIME_CHARGE` from `revenue_summary`.
- **Refund reversals** = positive `REFUND_REVERSAL.total_amount`, shown as a positive amount and subtracted from gross.
- **Net revenue** = sum of `floor_revenue[].net_revenue`; `grand_total` is not used because it keeps reversals positive.
- **Average per completed booking** = net revenue / date-filtered `status=COMPLETED` bookings total; `N/A` when the denominator is zero.
- **Pending bookings** = `HELD + CONFIRMED` from date-filtered `api/admin/bookings`.
- **Other statuses** = total bookings minus the four fetched statuses, so `EXPIRED`/`NO_SHOW` no longer create a gap in the status table.
- **Most used vehicle type** = highest count of `items[].vehicle_type` in the date-filtered bookings list; `N/A` when no bookings exist.
- **Daily and vehicle-type amounts** are gross collection activity from `analytics/revenue`, not net revenue. Vehicle rows have one money column (`Collected amount`) plus a `Bookings` count; the old duplicate amount column was a mapping bug.
- **Bookings with collections** is the floor's `booking_count` (`COUNT(DISTINCT booking_id)` for collections created in range), so it can exceed the booked-from total and is labelled accordingly.
- **Floor contribution** = highest-net floor's share of the sum of floor net revenue.

When a dataset is empty, the report shows explicit “No data for the selected period” rows, `N/A` where a denominator is zero, and a chart image with an empty-state message.

## Files

| File | Role |
|---|---|
| `src/services/report_generator.py` | Fetch, validate, derive metrics, draw chart and logo, expose the shared builder, render DOCX |
| `src/services/pdf_report.py` | ReportLab renderer consuming the same builder result |
| `src/static/fonts/Inter-Regular.ttf`, `Inter-SemiBold.ttf` | Bundled Inter assets for PDF and DOCX embedding |
| `src/templates/revenue_report_template.docx` | Predefined two-page template with docxtpl placeholders |
| `tools/build_revenue_report_template.py` | Reproducible builder for the template binary |
| `src/api/reports.py` | Both download endpoints |
| `src/templates/super_admin_analytics.html` | Two download buttons and response-filename handling |
| `tests/test_revenue_report.py` | Builder, DOCX, PDF and endpoint tests |
| `tests/test_frontend_audit.py` | Static regression for both download controls |
| `documents/markdown/api.md` | Canonical endpoint contract |
| `requirements.txt` | Adds `docxtpl>=0.20.0`, `reportlab>=4.0.0`; `pypdf>=4.0.0` is test-only |

## Report layout

- Both pages start with the dark `#0F172A` ticket-style brand band: `logo-dark.webp` (the same light-on-dark variant used by the parking pass) at left, white report title, period, generated-at/by and a crimson hairline sampled from the wave artwork. A full-width, aspect-preserved crop of `Login.webp` (`y=70%–82.5%`) sits immediately below the navy band as a decorative wave; no report text sits on it. The body stays white/pale blue.
- Page 1: four KPI cards (`gross_revenue`, `total_refunds`, `net_revenue`, `completed_bookings`), `avg_revenue_per_booking`, booking status summary (including `other_bookings`), `collection_rows`, `executive_summary` card and `basis_note`.
- Page 2: `floor_rows`, `vehicle_rows`, `daily_chart` (Pillow PNG via `InlineImage`), four `insights`, `observations`, `contribution_text`. The chart is a 1600×620 PNG inserted at 6.6 in so it fits the 7.1 in content width. Labels use Pillow's bundled default font at size 34 instead of the tiny default; ranges over 14 days shorten x-axis labels to `DD`, and ranges over 10 days omit per-bar amount labels, leaving exact amounts in the adjacent Daily collections table.
- One `w:pageBreakBefore` on the page-2 heading divides the two pages; there is no standalone page-break paragraph or blank page. A third page is allowed only for genuine overflow. The brand band, wave band and footer `PAGE`/`NUMPAGES` fields repeat on every page. The PDF uses the same sections and values with ReportLab and Inter TTFs.

Rebuild the template after changing its structure:

```powershell
.\.venv\Scripts\python.exe tools\build_revenue_report_template.py
```

## Sample

`documents/samples/QSPARK_Revenue_Report_2026-11-01_to_2026-11-30.docx` from the original DOCX-only work is generated from **synthetic sample data** and is now superseded. It is not a production financial record and must not be used for reconciliation.

### Redesign artifacts (30 Nov 2026)

The final two-page DOCX and PDF in `documents/samples/acceptance/` were generated from live ORDS data for `2026-11-01`–`2026-11-30`: gross `₹10,807.07`, refunds `₹225.00`, net `₹10,582.07`, `62` bookings. Both carry the repeating navy logo band and `Login.webp` wave band on every page. Both buttons were clicked in Chromium; both downloads returned `200`, and Word 16.0 rendered the DOCX as exactly two pages. `documents/samples/acceptance/redesign_verification.json` records the current source values and checks; `documents/samples/acceptance/previews/` holds a rendered PNG for every page of both formats. See `documents/markdown/test-results.md` for commands, results and limitations.

An earlier same-range live snapshot reconciled to `₹7,669.57 - ₹225.00 = ₹7,444.57` with `61` bookings. The final live regeneration includes one additional `₹47.50` booking charge and one additional `₹3,090.00` overtime collection written to ORDS during the session. No calculation was changed to force either figure; the report renders whatever ORDS returns for the selected period.

Aggregation bases remain distinct: total bookings is keyed on `booked_from`; floor booking counts are collection-based `COUNT(DISTINCT booking_id)`, so the earlier snapshot's floor count sum was `67` against `61` total bookings; `by_vehicle_type` is a separate ORDS projection, so its earlier `₹6,709.57` sum is not the `₹7,669.57` gross total. These differences are labelled in the report and documented here rather than silently adjusted.

### Earlier acceptance artifacts — pre-redesign (30 Nov 2026)

Real ORDS data for `2026-11-01`–`2026-11-30` produced gross collections `₹7,669.57`, refund reversals `₹225.00`, net revenue `₹7,444.57`, 61 total bookings, 4 completed, 13 cancelled and 42 pending. All nine ORDS calls received the same date filter. Word 16.0 rendered the downloaded DOCX as exactly three pages with two manual page breaks, five tables and one chart.

The real-data DOCX/PDF pair and an empty-data October pair are in `documents/samples/acceptance/`. The empty report was generated from real ORDS data for `2026-10-01`–`2026-10-31`; it shows the `No data` / `N/A` fallbacks and also renders as three pages in Word. See `documents/markdown/test-results.md` for the commands and results.

## Dependencies

`docxtpl>=0.20.0`, `reportlab>=4.0.0` and test-only `pypdf>=4.0.0` were added to `requirements.txt`; Jinja2, lxml and Pillow were already available. The Inter TTFs were derived once from Google Fonts with fontTools and committed; runtime needs no fontTools or external converter. No Node/npm dependency or frontend build step was added.

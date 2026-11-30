# Revenue Collection Report (DOCX)

## Scope

Super Admin Analytics now offers a **Download DOCX** button next to the existing CSV downloads. It calls `GET /api/admin/reports/revenue-download`, which renders a predefined three-page Word report from live ORDS data. The backend is the only place that calculates financial figures.

Implementation plan: `documents/markdown/revenue-report-implementation-plan.md`.

## Endpoint

`GET /api/admin/reports/revenue-download?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD`

- Role: `SUPER_ADMIN` only.
- Defaults: first day of the current month to today.
- Invalid format or `date_from > date_to` → `400`.
- ORDS failure → `502`; no partial DOCX is returned.
- Response: `application/vnd.openxmlformats-officedocument.wordprocessingml.document` attachment named `QSPARK_Revenue_Report_<from>_to_<to>.docx`.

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
- **Most used vehicle type** = highest count of `items[].vehicle_type` in the date-filtered bookings list; `N/A` when no bookings exist.
- **Daily and vehicle-type amounts** are gross collection activity from `analytics/revenue`, not net revenue.
- **Floor contribution** = highest-net floor's share of the sum of floor net revenue.

When a dataset is empty, the report shows explicit “No data for the selected period” rows, `N/A` where a denominator is zero, and a chart image with an empty-state message.

## Files

| File | Role |
|---|---|
| `src/services/report_generator.py` | Fetch, validate, derive metrics, draw daily chart, render DOCX |
| `src/templates/revenue_report_template.docx` | Predefined template with docxtpl placeholders |
| `tools/build_revenue_report_template.py` | Reproducible builder for the template binary |
| `src/api/reports.py` | Download endpoint |
| `src/templates/super_admin_analytics.html` | Download button and response-filename handling |
| `tests/test_revenue_report.py` | Generator and endpoint tests |
| `tests/test_frontend_audit.py` | Static regression for the download control |
| `documents/markdown/api.md` | Canonical endpoint contract |
| `requirements.txt` | Adds `docxtpl>=0.20.0` |

## Template placeholders

- Page 1: `report_period`, `generated_at`, `generated_by`, `gross_revenue`, `total_refunds`, `net_revenue`, `avg_revenue_per_booking`, `executive_summary`.
- Page 2: `total_bookings`, `completed_bookings`, `cancelled_bookings`, `pending_bookings`, `collection_rows`, `floor_rows`, `vehicle_rows`.
- Page 3: `daily_chart` (Pillow PNG via `InlineImage`), `highest_day`, `highest_floor`, `most_used_vehicle`, `contribution_text`, `observations`.

Rebuild the template after changing its structure:

```powershell
.\.venv\Scripts\python.exe tools\build_revenue_report_template.py
```

## Sample

`documents/samples/QSPARK_Revenue_Report_2026-11-01_to_2026-11-30.docx` is generated from **synthetic sample data** to demonstrate layout only. It is not a production financial record and must not be used for reconciliation.

### Final acceptance artifacts (30 Nov 2026)

Real ORDS data for `2026-11-01`–`2026-11-30` produced gross collections `₹7,669.57`, refund reversals `₹225.00`, net revenue `₹7,444.57`, 61 total bookings, 4 completed, 13 cancelled and 42 pending. All nine ORDS calls received the same date filter. Word 16.0 rendered the downloaded DOCX as exactly three pages with two manual page breaks, five tables and one chart.

The real-data DOCX/PDF pair and an empty-data October pair are in `documents/samples/acceptance/`. The empty report was generated from real ORDS data for `2026-10-01`–`2026-10-31`; it shows the `No data` / `N/A` fallbacks and also renders as three pages in Word. See `documents/markdown/test-results.md` for the commands and results.

## Dependencies

`docxtpl>=0.20.0` was added to `requirements.txt`; it installed `python-docx 1.2.0`. Jinja2, lxml and Pillow were already available. No Node/npm dependency or frontend build step was added.

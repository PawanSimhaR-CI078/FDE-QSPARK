# QSPARK Revenue Report Implementation Plan (revised)

**Date:** 2026-11-30
**Status:** Implemented 2026-11-30 after dependency and data-semantics verification. See `documents/markdown/revenue-report.md` and `documents/markdown/test-results.md`.

## Verification results (before implementation)

| Check | Result |
|---|---|
| `docxtpl` / `python-docx` installed | **No** — installed `docxtpl 0.20.2`, which pulled `python-docx 1.2.0`; Jinja2 3.1.6, lxml 6.1.3, Pillow already present. `matplotlib` absent → charts drawn with Pillow. |
| Avoid self-HTTP calls | Report module calls `ords_get()` directly with actor context; no `requests.get` to own Flask app. |
| Cancelled booking counts | Available via `GET /api/admin/bookings?status=CANCELLED&date_from&date_to` → `total`. |
| Pending statuses | `HELD` + `CONFIRMED` (not COMPLETED/CANCELLED/EXPIRED), via same endpoint with `status` filter. |
| Vehicle-type booking counts | Not a dedicated API; derivable by counting `items[].vehicle_type` from `/api/admin/bookings` with date filters (server-side Python). |
| Highest-used vehicle type | Derivable from that count; if bookings list is empty → "N/A". |
| Average revenue per booking denominator | Use date-filtered `?status=COMPLETED` total from `/api/admin/bookings`. **Do not use** `analytics/overview.completed_bookings` (no date filter in actual PL/SQL). |
| Floor contribution denominator | Use sum of `floor_revenue[].net_revenue`, **not** `grand_total` (grand_total keeps REFUND_REVERSAL positive). |
| Refund sign | `revenue_summary` REFUND_REVERSAL `total_amount` is positive; present as positive "amount refunded", subtract from gross to get net. |
| Reconciliation | gross (BOOKING_CHARGE + OVERTIME_CHARGE) − refunds must equal sum of `floor_revenue[].net_revenue`; if mismatched, use `net_revenue` from `reports/revenue` as authoritative and record a note. |
| Daily/vehicle amounts | `analytics/revenue` by_day/by_vehicle_type are **gross** (`SUM(rc.amount)`); label as collection activity, not net. |

## Five APIs consumed (all called through `ords_get` with identical date params)

1. `api/admin/reports/revenue` → `floor_revenue[]`, `grand_total`
2. `api/admin/reports/revenue-summary` → `revenue_summary[]`
3. `api/super-admin/analytics/overview` → `total_customers`, `total_slots`, `occupancy_percent` (context only)
4. `api/super-admin/analytics/revenue` → `by_day[]`, `by_vehicle_type[]`, `by_floor[]`
5. `api/admin/bookings` → `items[]`, `total` with `status` filter for booking counts and vehicle-type usage

No wallet-history API is used. No new tables or ORDS handlers. No client-side financial calculation.

## Files to create

| File | Responsibility |
|---|---|
| `tools/build_revenue_report_template.py` | One-off reproducible generator for the DOCX template (headers, footer with page field, placeholders, dynamic table rows, chart slot). |
| `src/templates/revenue_report_template.docx` | Reusable template binary with Jinja/docxtpl placeholders. |
| `src/services/report_generator.py` | Fetch + validate + derive metrics + render DOCX; returns `(bytes, filename)`. |
| `tests/test_revenue_report.py` | Endpoint + generator tests (auth, dates, empty data, reconciliation, docx validity). |
| `documents/markdown/revenue-report.md` | Design, metric definitions, template placeholder map, verification notes. |

## Files to modify

| File | Change |
|---|---|
| `requirements.txt` | Add `docxtpl>=0.20.0`. |
| `src/api/reports.py` | Add `GET /revenue-download` (SUPER_ADMIN only), date validation, `send_file`-style response. |
| `src/templates/super_admin_analytics.html` | Add one DOCX download button in existing "Report downloads" card; derive filename from date inputs. |
| `documents/markdown/api.md` | Document the new endpoint. |
| `documents/markdown/test-results.md` | Record actual test runs. |

## Template placeholder map

Page 1: `{{report_title}}`, `{{report_period}}`, `{{generated_at}}`, `{{generated_by}}`, `{{gross_revenue}}`, `{{net_revenue}}`, `{{total_refunds}}`, `{{avg_revenue_per_booking}}`, `{{executive_summary}}`.

Page 2: `{{total_bookings}}`, `{{completed_bookings}}`, `{{cancelled_bookings}}`, `{{pending_bookings}}`, `{%tr for r in collection_rows %}…{%tr endfor %}` (collection type), `{%tr for r in floor_rows %}…{%tr endfor %}` (floor), `{%tr for r in vehicle_rows %}…{%tr endfor %}` (vehicle type).

Page 3: `{{daily_chart}}` (Pillow PNG via `InlineImage`), `{{highest_day}}`, `{{highest_floor}}`, `{{most_used_vehicle}}`, `{{contribution_text}}`, `{{observations}}`.

Empty data → "No data for the selected period"; zero denominators → `N/A`.

## Auth / validation

`GET /api/admin/reports/revenue-download?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD`, guarded by `@require_role("SUPER_ADMIN")`. Defaults: first day of current month → today. Reject malformed dates and `date_from > date_to` with 400. Filename: `QSPARK_Revenue_Report_<from>_to_<to>.docx`.

## Tests (TDD order)

1. Invalid dates → 400; unauthorized (ADMIN/CUSTOMER/anonymous) → 403/401.
2. All five ORDS calls carry identical `date_from`/`date_to` and actor params.
3. Metrics: gross − refunds = net; no double-counted reversals; avg uses filtered completed count; N/A on zero denominator.
4. Empty ORDS payloads → docx still generated, "No data" text, no crashes.
5. Generated bytes open with `python-docx`; no unresolved `{{`/`{%`; page header/footer present.
6. Filename and mimetype/Content-Disposition correct.
7. Full existing suite for regressions.

## Review focus (uncovered by unit tests)

- ORDS returns HTTP 200 with business `code` != 200 → treated as failure, no partial report.
- `analytics/overview` date filter inconsistency → never used for period financials.
- Very large booking list → chart/table capped, document stays ~3 pages.
- Missing/null fields in any response → `.get()` defaults, no `None` arithmetic.

# Revenue Collection Report Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the current basic three-page DOCX report with a branded two-page DOCX + PDF report generated from one shared ORDS-derived data object, without touching financial logic.

**Architecture:** `build_revenue_report_data()` becomes the single source of all report values and images. `render_docx()` uses a redesigned docxtpl template; `render_pdf()` uses ReportLab with bundled Inter fonts. Both Flask endpoints call the same builder and differ only in renderer and MIME type.

**Tech Stack:** Python 3, Flask, docxtpl/python-docx, Pillow, ReportLab, Jinja2, vanilla JS + QS, compiled Tailwind, pytest/Playwright.

**Spec:** `documents/markdown/revenue-report-redesign-design.md`, `documents/markdown/revenue-report.md`, `AGENTS.md`.

## Global Constraints

- No Oracle schema, ORDS handler, wallet, booking, revenue or financial-calculation changes.
- Every ORDS request uses the identical validated `date_from`/`date_to`; invalid or reversed ranges return 400 before any ORDS call.
- `ReportDataError` covers non-200 ORDS and ORDS `code` errors; downloads return JSON 502, never partial files.
- Both download endpoints are `@require_role("SUPER_ADMIN")`; CSRF stays on for all writes, no `@csrf.exempt`.
- Existing `GET /api/admin/reports/revenue-download` keeps its DOCX behaviour and filename.
- No Node/npm/CDN; Tailwind stays compiled; page JS goes through `QS` and `QSUI`.
- Accent `#2563EB`, Inter preferred with sans-serif fallback, dark-navy headings, dark-gray body.
- Two balanced pages for normal data; a third page only from genuine row overflow. No forced break before insights.
- Dependencies already pinned: `python-docx==1.2.0`, `docxtpl==0.20.2`, `pillow==13.0.0`; add `reportlab>=4.0.0`.

## Review Focus

1. **Empty ORDS dataset** → both formats still render, show `No data`/`N/A`, no zero-division. Test: `test_shared_builder_empty_data` and `test_pdf_render_empty_data` in Task 1/3.
2. **Malformed or reversed dates** → 400 with no ORDS call. Test: existing `test_revenue_download_rejects_invalid_dates` plus new PDF variant in Task 4.
3. **Unauthorized download** → anonymous 401, CUSTOMER/ADMIN 403 on both endpoints. Test: `test_both_downloads_require_super_admin` in Task 4.
4. **Status/count mismatch** → residual `Other statuses` row makes status totals equal the API total; floor and vehicle headings state their real basis. Test: `test_status_residual_and_table_labels` in Task 1.
5. **Renderer/font failure** → missing font or broken PDF build returns JSON 502, not a corrupt PDF. Test: `test_pdf_render_error_returns_502` in Task 3/4.

---

### Task 1: Shared report-data builder and presentation fixes

**Files:**
- Modify: `src/services/report_generator.py`
- Test: `tests/test_revenue_report.py`

**Interfaces:**
- Consumes: existing `ords_get`, `parse_report_dates`, `ReportDataError`, `FakeReportClient`.
- Produces: `build_revenue_report_data(date_from=None, date_to=None, *, actor_user_id=None, actor_role=None, generated_by="", client=None) -> dict` with keys `date_from`, `date_to`, `report_period`, `generated_at`, `generated_by`, `gross_revenue`, `total_refunds`, `net_revenue`, `avg_revenue_per_booking`, `completed_bookings`, `cancelled_bookings`, `pending_bookings`, `other_bookings`, `total_bookings`, `executive_summary`, `collection_rows`, `floor_rows`, `vehicle_rows`, `insights`, `observations`, `daily_points`, `daily_chart_png`, `logo_png`, `column_labels` (`floor_bookings`, `vehicle_amount`). Task 1 leaves `generate_revenue_report(...)` as the existing wrapper; Task 2 switches it to `render_docx(data)`.

- [ ] **Step 1: Write failing tests** in `tests/test_revenue_report.py` for: builder output keys above; `other_bookings == total - (completed+cancelled+held+confirmed)` using a client with `EXPIRED=2` in `status_totals`; `vehicle_rows` has exactly one money column (`collected_amount`) and no `gross`; `floor_rows` header/basis text is `Bookings with collections`; empty data still yields all fallback strings and `insights` with `N/A`.
- [ ] **Step 2: Run** `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py -q`; expected FAIL on missing builder/keys.
- [ ] **Step 3: Implement** `build_revenue_report_data` by moving the existing ORDS fetch and metric code unchanged; add only the residual-status value, corrected vehicle row dict, basis text, insight dicts and in-memory PNG bytes for the logo (`src/static/images/logo-dark.webp` via Pillow) and daily chart. Keep `_money`, `parse_report_dates`, `_fetch`, `ReportDataError` behaviour intact and leave the current DOCX wrapper working; no renderer change in this task.
- [ ] **Step 4: Run** the focused tests; expected PASS. Then run `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py -q`.
- [ ] **Step 5: Commit** `src/services/report_generator.py` and `tests/test_revenue_report.py`.

### Task 2: Redesigned DOCX template and renderer

**Files:**
- Modify: `tools/build_revenue_report_template.py`, `src/templates/revenue_report_template.docx`, `src/services/report_generator.py`, `tests/test_revenue_report.py`

**Interfaces:**
- Consumes: Task 1 data dict; `logo_png`, `daily_chart_png` are PNG bytes.
- Produces: `render_docx(data: dict) -> bytes`; DOCX template placeholders match the data keys exactly.

- [ ] **Step 1: Write failing tests** asserting the rendered DOCX has the logo in the header (header part contains an image relationship), a body chart (`len(inline_shapes) == 1`), no more than one forced page break, KPI text `Gross collections`/`Refund Reversals`/`Net Revenue`/`Completed Bookings`, both download-table headings, all four insight labels, and all existing money/date/`Test Admin` assertions retained.
- [ ] **Step 2: Run** the new tests; expected FAIL on template placeholders/layout.
- [ ] **Step 3: Rewrite `tools/build_revenue_report_template.py`** to build a two-section document: page 1 header logo + title + period + generated metadata, 2×2 shaded KPI table, status table (including `Other statuses`), collections table, summary; one `add_page_break()`; page 2 floor table, vehicle table, large chart, 2×2 insight cards, observations. Use helper functions for shaded cells, blue header rows and right-aligned money. Set all runs to Inter with sans-serif fallback, navy headings and dark-gray body. Footer uses `PAGE`/`NUMPAGES` fields. Rebuild the template by running `.\.venv\Scripts\python.exe tools/build_revenue_report_template.py`.
- [ ] **Step 4: Implement `render_docx(data)`** in `src/services/report_generator.py` using `DocxTemplate`, `InlineImage` for header logo and chart, `jinja2.Environment(autoescape=True)`, and `BytesIO` output.
- [ ] **Step 5: Run** focused tests; expected PASS. Rebuild Tailwind only if template/JS utility classes changed (they are not in this task).
- [ ] **Step 6: Commit** template builder, template DOCX, renderer and tests.

### Task 3: PDF renderer, Inter font assets and dependency

**Files:**
- Create: `src/static/fonts/Inter-Regular.ttf`, `src/static/fonts/Inter-SemiBold.ttf`, `src/services/pdf_report.py`
- Modify: `requirements.txt`, `src/services/report_generator.py`, `tests/test_revenue_report.py`

**Interfaces:**
- Consumes: Task 1 data dict; `daily_chart_png`/`logo_png` bytes.
- Produces: `render_pdf(data: dict) -> bytes` re-exported from `src.services.report_generator`; `generate_revenue_pdf(...) -> (bytes, filename)`.

- [ ] **Step 1: Add dependency and font assets.** Append `reportlab>=4.0.0` to `requirements.txt`; install it with `.\.venv\Scripts\python.exe -m pip install "reportlab>=4.0.0"`. Obtain the two Inter TTF files from the official Inter release (Google Fonts / rsms/inter), save them under `src/static/fonts/`, and record the source URL in a one-line comment in `src/services/pdf_report.py`. Verify with ReportLab's `TTFont` that both register successfully.
- [ ] **Step 2: Write failing tests** asserting PDF bytes start with `%PDF`, contain the period text, all four insight labels and both table headings; empty data produces a valid PDF; a monkeypatched font registration failure raises a `ReportDataError`-style exception handled by the endpoint in Task 4.
- [ ] **Step 3: Run** the tests; expected FAIL on missing `render_pdf`.
- [ ] **Step 4: Implement `src/services/pdf_report.py`** with ReportLab `SimpleDocTemplate`/`canvas`: A4, 1.6 cm margins, registered Inter fonts, navy headings, `#2563EB` KPI/insight card fills, two pages separated by one `PageBreak`, `KeepTogether` around each table and the chart, page-number footer. Render from the data dict only; never re-fetch or recompute money. Wrap unexpected rendering failures in a dedicated exception the endpoint maps to 502.
- [ ] **Step 5: Run** focused tests; expected PASS.
- [ ] **Step 6: Commit** font assets, dependency, renderer and tests.

### Task 4: PDF endpoint, frontend buttons and documentation

**Files:**
- Modify: `src/api/reports.py`, `src/templates/super_admin_analytics.html`, `tests/test_revenue_report.py`, `tests/test_frontend_audit.py`, `documents/markdown/api.md`, `documents/markdown/revenue-report.md`

**Interfaces:**
- Consumes: `generate_revenue_report`, `generate_revenue_pdf`, `parse_report_dates`.
- Produces: `GET /api/admin/reports/revenue-download.pdf`, Super Admin only.

- [ ] **Step 1: Write failing tests**: PDF endpoint 200 with `application/pdf`, `.pdf` filename, same date params on every ORDS call; invalid dates 400; anonymous 401, CUSTOMER/ADMIN 403; frontend audit finds both `[data-download]` buttons with labels `Download PDF` and `Download Word (.docx)`.
- [ ] **Step 2: Run** the tests; expected FAIL on 404/missing button.
- [ ] **Step 3: Implement** the PDF endpoint in `src/api/reports.py`, mirroring the DOCX endpoint and mapping renderer failures to JSON 502. Add the two buttons in `src/templates/super_admin_analytics.html`; keep the existing `data-download` handler unchanged so both share `query()` and filename parsing.
- [ ] **Step 4: Update** `documents/markdown/api.md` (new route contract) and `documents/markdown/revenue-report.md` (layout, two formats, corrected table basis) from the actual code.
- [ ] **Step 5: Run** `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py tests/test_frontend_audit.py -q`; expected PASS.
- [ ] **Step 6: Commit** endpoint, template, tests and docs.

### Task 5: Real-data generation, visual review and full verification

**Files:**
- Create: `documents/samples/acceptance/QSPARK_Revenue_Report_2026-11-01_to_2026-11-30_v2.docx`, matching `.pdf`, and per-page rendered previews.
- Modify: `documents/markdown/test-results.md`.

**Interfaces:**
- Consumes: both download endpoints against real ORDS with `date_from=2026-11-01`, `date_to=2026-11-30`.

- [ ] **Step 1: Generate real DOCX and PDF** from one builder result; assert identical figures and date filters; record byte sizes and hashes.
- [ ] **Step 2: Render and inspect every page of both formats** (Word COM for DOCX; Chromium/PDF viewer for PDF). Capture screenshots of every page under `documents/samples/acceptance/`; verify logo, chart size, table styling, currency, page numbers, and two-page balance. If normal data spills to a third page, adjust spacing in Task 2/4 and regenerate.
- [ ] **Step 3: Browser verification** on port 5000: Super Admin session, both buttons clicked, `200` responses, correct filenames, no page errors; unauthorized requests still 401/403.
- [ ] **Step 4: Run tests** `.\.venv\Scripts\python.exe -m pytest tests/test_revenue_report.py -q`, `.\.venv\Scripts\python.exe -m pytest tests/test_frontend_audit.py -q`, then `.\.venv\Scripts\python.exe -m pytest -q`. Record exact outputs in `documents/markdown/test-results.md`, including any limitation.
- [ ] **Step 5: Commit** samples and test-results documentation.

"""Revenue Collection Report endpoint and generator tests."""

import re
from io import BytesIO

import pytest
from docx import Document
from pypdf import PdfReader

from tests.conftest import FakeResponse


BOOKING_ITEMS = [
    {"booking_reference": "QSP-1", "vehicle_type": "Car"},
    {"booking_reference": "QSP-2", "vehicle_type": "Car"},
    {"booking_reference": "QSP-3", "vehicle_type": "Car"},
    {"booking_reference": "QSP-4", "vehicle_type": "Bike"},
    {"booking_reference": "QSP-5", "vehicle_type": "Bike"},
]


class FakeReportClient:
    def __init__(self, responses, status_totals, booking_items=None):
        self.responses = responses
        self.status_totals = status_totals
        self.booking_items = booking_items if booking_items is not None else BOOKING_ITEMS
        self.calls = []

    def __call__(self, path, params=None, actor_user_id=None, actor_role=None):
        self.calls.append({
            "path": path,
            "params": dict(params or {}),
            "actor_user_id": actor_user_id,
            "actor_role": actor_role,
        })
        if path == "api/admin/bookings" and params and params.get("status"):
            return 200, {"items": [], "total": self.status_totals.get(params["status"], 0)}
        if path == "api/admin/bookings":
            return 200, {"items": self.booking_items, "total": len(self.booking_items)}
        return 200, self.responses[path]


@pytest.fixture
def populated_report_client():
    return FakeReportClient(
        responses={
            "api/admin/reports/revenue": {
                "floor_revenue": [
                    {"floor_code": "F1", "booking_count": 2,
                     "total_revenue": 120.0, "net_revenue": 100.0},
                    {"floor_code": "F2", "booking_count": 1,
                     "total_revenue": 30.0, "net_revenue": 30.0},
                ],
                "grand_total": 150.0,
            },
            "api/admin/reports/revenue-summary": {
                "revenue_summary": [
                    {"collection_type": "BOOKING_CHARGE", "count": 3, "total_amount": 130.0},
                    {"collection_type": "OVERTIME_CHARGE", "count": 1, "total_amount": 20.0},
                    {"collection_type": "REFUND_REVERSAL", "count": 1, "total_amount": 20.0},
                ],
            },
            "api/super-admin/analytics/overview": {
                "total_customers": 12, "total_slots": 20, "occupancy_percent": 35,
            },
            "api/super-admin/analytics/revenue": {
                "by_floor": [{"floor_code": "F1", "amount": 120.0},
                             {"floor_code": "F2", "amount": 30.0}],
                "by_vehicle_type": [{"type_name": "Car", "amount": 100.0},
                                    {"type_name": "Bike", "amount": 50.0}],
                "by_day": [{"day": "2026-11-01", "amount": 80.0},
                           {"day": "2026-11-02", "amount": 70.0}],
            },
        },
        status_totals={"COMPLETED": 3, "CANCELLED": 1, "HELD": 1, "CONFIRMED": 1},
    )


def docx_text(document):
    parts = []
    for section in document.sections:
        parts.extend(p.text for p in section.header.paragraphs)
        for table in section.header.tables:
            for row in table.rows:
                parts.extend(cell.text for cell in row.cells)
    parts.extend(p.text for p in document.paragraphs)
    for table in document.tables:
        for row in table.rows:
            parts.extend(cell.text for cell in row.cells)
    return "\n".join(parts)


def _builder():
    module = __import__("src.services.report_generator",
                        fromlist=["build_revenue_report_data"])
    builder = getattr(module, "build_revenue_report_data", None)
    assert builder is not None, "build_revenue_report_data is missing"
    return builder


def test_shared_builder_exposes_one_data_dict_for_both_formats(populated_report_client):
    data = _builder()(
        "2026-11-01", "2026-11-30", actor_user_id=7, actor_role="SUPER_ADMIN",
        generated_by="Test Admin", client=populated_report_client,
    )

    expected_keys = {
        "date_from", "date_to", "report_period", "generated_at", "generated_by",
        "gross_revenue", "total_refunds", "net_revenue", "avg_revenue_per_booking",
        "completed_bookings", "cancelled_bookings", "pending_bookings",
        "other_bookings", "total_bookings", "executive_summary", "collection_rows",
        "floor_rows", "vehicle_rows", "insights", "observations", "daily_points",
        "daily_chart_png", "logo_png", "wave_png", "column_labels", "basis_note",
        "reconciliation",
    }
    assert expected_keys <= set(data), expected_keys - set(data)
    assert data["gross_revenue"] == "₹150.00"
    assert data["net_revenue"] == "₹130.00"
    assert data["daily_points"] == [
        {"day": "2026-11-01", "amount": 80.0},
        {"day": "2026-11-02", "amount": 70.0},
    ]
    assert data["daily_chart_png"].startswith(b"\x89PNG")
    assert data["logo_png"].startswith(b"\x89PNG")
    assert "collection date" in data["basis_note"]
    assert "booking start date" in data["basis_note"]


def test_daily_chart_font_is_readable_at_report_width():
    module = __import__("src.services.report_generator", fromlist=["_chart_font"])
    assert hasattr(module, "_chart_font"), "chart needs a shared readable font helper"
    font = module._chart_font()

    bbox = font.getbbox("1,234.56")
    assert bbox[3] - bbox[1] >= 28


def test_daily_chart_shortens_day_labels_for_long_ranges():
    module = __import__("src.services.report_generator", fromlist=["_day_label"])
    assert hasattr(module, "_day_label"), "chart needs a long-range label helper"

    assert module._day_label("2026-11-01", 2) == "11-01"
    assert module._day_label("2026-11-01", 31) == "01"
    assert module._show_amount_labels(10) is True
    assert module._show_amount_labels(14) is False
    assert module._show_amount_labels(31) is False


def test_status_residual_and_table_labels_reconcile_to_api_total():
    client = FakeReportClient(
        responses={
            "api/admin/reports/revenue": {"floor_revenue": [], "grand_total": 0},
            "api/admin/reports/revenue-summary": {"revenue_summary": []},
            "api/super-admin/analytics/overview": {},
            "api/super-admin/analytics/revenue": {
                "by_floor": [], "by_vehicle_type": [], "by_day": [],
            },
        },
        status_totals={"COMPLETED": 3, "EXPIRED": 2},
    )
    data = _builder()("2026-11-01", "2026-11-30", client=client)

    assert data["total_bookings"] == 5
    assert data["other_bookings"] == 2
    assert data["column_labels"]["floor_bookings"] == "Bookings with collections"
    assert data["column_labels"]["vehicle_amount"] == "Collected amount"


def test_vehicle_rows_have_one_money_column(populated_report_client):
    data = _builder()(client=populated_report_client)
    assert data["vehicle_rows"]
    for row in data["vehicle_rows"]:
        assert set(row) == {"type", "collected_amount", "bookings"}, row


def test_shared_builder_handles_empty_data():
    client = FakeReportClient(
        responses={
            "api/admin/reports/revenue": {"floor_revenue": [], "grand_total": 0},
            "api/admin/reports/revenue-summary": {"revenue_summary": []},
            "api/super-admin/analytics/overview": {},
            "api/super-admin/analytics/revenue": {
                "by_floor": [], "by_vehicle_type": [], "by_day": [],
            },
        },
        status_totals={},
        booking_items=[],
    )
    data = _builder()(client=client)
    text = "\n".join(str(value) for value in data.values())
    for expected in (
        "No collection data for the selected period",
        "No floor revenue for the selected period",
        "No vehicle activity for the selected period",
        "N/A",
    ):
        assert expected in text, expected
    assert len(data["insights"]) == 4
    assert all("N/A" in str(item["value"]) for item in data["insights"])


def test_generate_revenue_report_uses_one_filtered_dataset_and_verified_metrics(
        populated_report_client):
    from src.services.report_generator import generate_revenue_report

    payload, filename = generate_revenue_report(
        "2026-11-01", "2026-11-30", actor_user_id=7, actor_role="SUPER_ADMIN",
        generated_by="Test Admin", client=populated_report_client,
    )

    assert filename == "QSPARK_Revenue_Report_2026-11-01_to_2026-11-30.docx"
    assert payload.startswith(b"PK")

    calls = populated_report_client.calls
    assert {call["path"] for call in calls} == {
        "api/admin/reports/revenue",
        "api/admin/reports/revenue-summary",
        "api/super-admin/analytics/overview",
        "api/super-admin/analytics/revenue",
        "api/admin/bookings",
    }
    for call in calls:
        assert call["params"]["date_from"] == "2026-11-01"
        assert call["params"]["date_to"] == "2026-11-30"
        assert call["actor_user_id"] == 7
        assert call["actor_role"] == "SUPER_ADMIN"

    document = Document(BytesIO(payload))
    text = docx_text(document)
    for expected in (
        "₹150.00", "₹20.00", "₹130.00", "₹43.33",
        "3", "1", "2", "Car", "F1 contributes 76.9%",
        "2026-11-01", "Test Admin", "₹150.00 - ₹20.00 = ₹130.00",
    ):
        assert expected in text, expected
    assert "{{" not in text and "{%" not in text
    assert len(document.inline_shapes) == 1

    xml = document.part.blob.decode("utf-8")
    assert xml.count("w:pageBreakBefore") == 1


def test_docx_uses_branded_header_logo_and_one_body_chart(populated_report_client):
    payload, _ = _generator()(
        "2026-11-01", "2026-11-30", client=populated_report_client)
    document = Document(BytesIO(payload))

    header_xml = document.sections[0].header.part.blob.decode("utf-8")
    footer_xml = document.sections[0].footer.part.blob.decode("utf-8")
    assert "a:blip" in header_xml, "QSPARK logo missing from DOCX header"
    assert "Revenue Collection Report" in document.sections[0].header.paragraphs[0].text \
        or "Revenue Collection Report" in header_xml
    assert "PAGE" in footer_xml, "footer page-number field missing"
    assert len(document.inline_shapes) == 1, "body must contain only the daily chart"


def test_docx_layout_has_one_page_break_and_redesigned_labels(populated_report_client):
    payload, _ = _generator()(client=populated_report_client)
    document = Document(BytesIO(payload))
    text = docx_text(document)

    for expected in (
        "Gross Collections", "Refund Reversals", "Net Revenue", "Completed Bookings",
        "Other statuses", "Bookings with collections", "Collected amount",
        "Highest collection day", "Highest net revenue floor",
        "Most-used vehicle type", "Highest floor contribution",
        "Management observations",
    ):
        assert expected in text, expected
    assert document.part.blob.decode("utf-8").count("w:pageBreakBefore") == 1


def test_docx_header_has_dark_ticket_brand_band(populated_report_client):
    payload, _ = _generator()(
        "2026-11-01", "2026-11-30", generated_by="Test Admin",
        client=populated_report_client)
    document = Document(BytesIO(payload))
    header = document.sections[0].header

    assert header.tables, "dark brand band table missing from DOCX header"
    band = header.tables[0]
    assert 'w:fill="0F172A"' in band.rows[0].cells[0]._tc.xml
    header_xml = header.part.blob.decode("utf-8")
    assert "a:blip" in header_xml, "logo must sit inside the dark band"
    band_text = "\n".join(cell.text for row in band.rows for cell in row.cells)
    for expected in ("Revenue Collection Report", "2026-11-01", "2026-11-30",
                     "Test Admin"):
        assert expected in band_text, expected
    assert "collection date" in docx_text(document)
    assert "booking start date" in docx_text(document)
    assert document.paragraphs[0].text == "1 · Revenue overview"


def test_reconciliation_and_taller_chart_are_shared_by_both_formats(populated_report_client):
    from PIL import Image

    data = _builder()(client=populated_report_client)
    assert data["reconciliation"] == "₹150.00 - ₹20.00 = ₹130.00"
    width, height = Image.open(BytesIO(data["daily_chart_png"])).size
    assert 2.3 <= width / height <= 2.8, (width, height)


def test_shared_builder_supplies_aspect_preserving_wave_banner(populated_report_client):
    from PIL import Image

    data = _builder()(client=populated_report_client)
    assert data["wave_png"].startswith(b"\x89PNG")
    width, height = Image.open(BytesIO(data["wave_png"])).size
    assert 11 <= width / height <= 13, (width, height)


def test_docx_starts_page_two_from_the_heading_without_a_blank_page(populated_report_client):
    payload, _ = _generator()(client=populated_report_client)
    xml = Document(BytesIO(payload)).part.blob.decode("utf-8")

    assert 'w:type="page"' not in xml, "standalone page break creates a blank page"
    assert xml.count("w:pageBreakBefore") == 1


def test_docx_header_places_logo_and_wave_below_dark_band(populated_report_client):
    payload, _ = _generator()(
        "2026-11-01", "2026-11-30", client=populated_report_client)
    document = Document(BytesIO(payload))
    header = document.sections[0].header

    assert len(header.tables) >= 2, "wave accent table missing from DOCX header"
    assert 'w:fill="0F172A"' in header.tables[0].rows[0].cells[0]._tc.xml
    assert header.part.blob.decode("utf-8").count("a:blip") >= 2


def test_pdf_header_repeats_logo_and_wave_on_both_pages(populated_report_client):
    payload, _ = _pdf_exporter()(
        "2026-11-01", "2026-11-30", client=populated_report_client)
    reader = PdfReader(BytesIO(payload))

    assert len(reader.pages) == 2
    for page in reader.pages:
        assert len(page.images) >= 2, "PDF header must repeat the logo and wave"


def test_pdf_header_has_dark_ticket_brand_band_on_both_pages(populated_report_client):
    payload, _ = _pdf_exporter()(
        "2026-11-01", "2026-11-30", generated_by="Test Admin",
        actor_user_id=7, actor_role="SUPER_ADMIN", client=populated_report_client)
    reader = PdfReader(BytesIO(payload))
    assert len(reader.pages) == 2
    report_text = ""
    for page in reader.pages:
        content = page.get_contents().get_data()
        assert re.search(rb"0?\.0588\d*\s+0?\.0901\d*\s+0?\.1647\d*\s+rg", content), \
            "navy band fill missing"
        text = page.extract_text() or ""
        report_text += text
        for expected in ("Revenue Collection Report", "2026-11-01",
                         "2026-11-30", "Test Admin"):
            assert expected in text, expected
    for expected in ("collection date", "booking start date"):
        assert expected in report_text, expected


def _generator():
    module = __import__("src.services.report_generator",
                        fromlist=["generate_revenue_report"])
    return module.generate_revenue_report


def _pdf_exporter():
    module = __import__("src.services.report_generator",
                        fromlist=["generate_revenue_pdf"])
    exporter = getattr(module, "generate_revenue_pdf", None)
    assert exporter is not None, "generate_revenue_pdf is missing"
    return exporter


def test_pdf_uses_shared_data_and_renders_two_pages(populated_report_client):
    payload, filename = _pdf_exporter()(
        "2026-11-01", "2026-11-30", actor_user_id=7, actor_role="SUPER_ADMIN",
        generated_by="Test Admin", client=populated_report_client)

    assert filename == "QSPARK_Revenue_Report_2026-11-01_to_2026-11-30.pdf"
    assert payload.startswith(b"%PDF")
    reader = PdfReader(BytesIO(payload))
    assert len(reader.pages) == 2
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    for expected in (
        "2026-11-01", "2026-11-30", "Gross Collections", "Completed Bookings",
        "Bookings with collections", "Collected amount", "Highest collection day",
        "Highest net revenue floor", "Most-used vehicle type",
        "Highest floor contribution", "F1 contributes 76.9%", "Test Admin",
        "₹150.00 - ₹20.00 = ₹130.00", "Page 1 of 2",
    ):
        assert expected in text, expected


def test_pdf_handles_empty_data():
    client = FakeReportClient(
        responses={
            "api/admin/reports/revenue": {"floor_revenue": [], "grand_total": 0},
            "api/admin/reports/revenue-summary": {"revenue_summary": []},
            "api/super-admin/analytics/overview": {},
            "api/super-admin/analytics/revenue": {
                "by_floor": [], "by_vehicle_type": [], "by_day": [],
            },
        },
        status_totals={},
        booking_items=[],
    )
    payload, _ = _pdf_exporter()(client=client)
    reader = PdfReader(BytesIO(payload))
    assert len(reader.pages) == 2
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    for expected in ("No collection data for the selected period",
                     "No floor revenue", "N/A"):
        assert expected in text, expected


def test_generate_revenue_report_handles_empty_data_gracefully():
    from src.services.report_generator import generate_revenue_report

    empty_client = FakeReportClient(
        responses={
            "api/admin/reports/revenue": {"floor_revenue": [], "grand_total": 0},
            "api/admin/reports/revenue-summary": {"revenue_summary": []},
            "api/super-admin/analytics/overview": {},
            "api/super-admin/analytics/revenue": {
                "by_floor": [], "by_vehicle_type": [], "by_day": [],
            },
        },
        status_totals={},
        booking_items=[],
    )

    payload, _ = generate_revenue_report(
        "2026-11-01", "2026-11-30", client=empty_client,
    )

    text = docx_text(Document(BytesIO(payload)))
    for expected in (
        "No collection data for the selected period",
        "No floor revenue for the selected period",
        "No vehicle activity for the selected period",
        "No collection or booking activity was recorded for the selected period",
        "N/A",
    ):
        assert expected in text, expected
    assert "{{" not in text and "{%" not in text


def test_generate_revenue_report_rejects_ords_business_errors():
    from src.services.report_generator import ReportDataError, generate_revenue_report

    def broken_client(path, params=None, actor_user_id=None, actor_role=None):
        return 200, {"code": 404, "error": "User not found in system"}

    with pytest.raises(ReportDataError):
        generate_revenue_report("2026-11-01", "2026-11-30", client=broken_client)


@pytest.fixture
def configured_report_ords(fake_transport, populated_report_client):
    for path, payload in populated_report_client.responses.items():
        fake_transport.set("GET", path, FakeResponse(payload))
    fake_transport.set("GET", "api/admin/bookings", [
        FakeResponse({"items": BOOKING_ITEMS, "total": len(BOOKING_ITEMS)}),
        FakeResponse({"items": [], "total": 3}),
        FakeResponse({"items": [], "total": 1}),
        FakeResponse({"items": [], "total": 1}),
        FakeResponse({"items": [], "total": 1}),
    ])
    return fake_transport


def test_revenue_download_returns_a_docx_attachment(client, login, configured_report_ords):
    login(client, username="Test Admin")

    response = client.get(
        "/api/admin/reports/revenue-download?date_from=2026-11-01&date_to=2026-11-30")

    assert response.status_code == 200
    assert response.mimetype == (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert "QSPARK_Revenue_Report_2026-11-01_to_2026-11-30.docx" in response.headers[
        "Content-Disposition"]
    assert response.data.startswith(b"PK")
    assert "Net revenue" in docx_text(Document(BytesIO(response.data)))

    calls = configured_report_ords.calls_to("api/admin/bookings")
    assert len(calls) == 5
    assert calls[1]["params"]["status"] == "COMPLETED"
    for call in configured_report_ords.calls:
        assert call["params"]["actor_user_id"] == 1
        assert call["params"]["actor_role"] == "SUPER_ADMIN"


def test_revenue_pdf_download_returns_pdf_attachment(client, login, configured_report_ords):
    login(client, username="Test Admin")

    response = client.get(
        "/api/admin/reports/revenue-download.pdf"
        "?date_from=2026-11-01&date_to=2026-11-30")

    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert "QSPARK_Revenue_Report_2026-11-01_to_2026-11-30.pdf" in response.headers[
        "Content-Disposition"]
    assert response.data.startswith(b"%PDF")
    for call in configured_report_ords.calls:
        assert call["params"]["date_from"] == "2026-11-01"
        assert call["params"]["date_to"] == "2026-11-30"
        assert call["params"]["actor_user_id"] == 1
        assert call["params"]["actor_role"] == "SUPER_ADMIN"


def test_revenue_pdf_download_rejects_invalid_dates(client, login, configured_report_ords):
    login(client, username="Test Admin")
    response = client.get(
        "/api/admin/reports/revenue-download.pdf"
        "?date_from=2026-12-01&date_to=2026-11-01")
    assert response.status_code == 400
    assert response.get_json()["error"]
    assert configured_report_ords.calls == []


def test_revenue_pdf_download_requires_super_admin(client, login):
    url = ("/api/admin/reports/revenue-download.pdf"
           "?date_from=2026-11-01&date_to=2026-11-30")
    assert client.get(url).status_code == 401
    login(client, role="CUSTOMER", user_id=2, username="customer")
    assert client.get(url).status_code == 403
    login(client, role="ADMIN", user_id=3, username="admin")
    assert client.get(url).status_code == 403


def test_revenue_pdf_download_reports_render_failure(
        client, login, configured_report_ords, monkeypatch):
    from src.services.pdf_report import ReportRenderError
    monkeypatch.setattr(
        "src.api.reports.generate_revenue_pdf",
        lambda *args, **kwargs: (_ for _ in ()).throw(ReportRenderError("font boom")),
    )
    login(client, username="Test Admin")
    response = client.get(
        "/api/admin/reports/revenue-download.pdf"
        "?date_from=2026-11-01&date_to=2026-11-30")
    assert response.status_code == 502
    assert "font boom" in response.get_json()["error"]


def test_revenue_download_defaults_to_current_calendar_month(
        client, login, configured_report_ords):
    from datetime import date

    login(client)
    response = client.get("/api/admin/reports/revenue-download")

    assert response.status_code == 200
    today = date.today()
    first_call = configured_report_ords.calls[0]
    assert first_call["params"]["date_from"] == today.replace(day=1).isoformat()
    assert first_call["params"]["date_to"] == today.isoformat()


@pytest.fixture
def report_client(client, login):
    login(client)
    return client


@pytest.mark.parametrize("query", [
    "?date_from=not-a-date&date_to=2026-11-30",
    "?date_from=2026-11-30&date_to=not-a-date",
    "?date_from=2026-11-30&date_to=2026-11-01",
])
def test_revenue_download_rejects_invalid_dates(report_client, query):
    response = report_client.get("/api/admin/reports/revenue-download" + query)
    assert response.status_code == 400
    assert response.get_json()["error"]


def test_revenue_download_requires_super_admin(client, login):
    assert client.get("/api/admin/reports/revenue-download").status_code == 401

    login(client, role="ADMIN")
    assert client.get("/api/admin/reports/revenue-download").status_code == 403

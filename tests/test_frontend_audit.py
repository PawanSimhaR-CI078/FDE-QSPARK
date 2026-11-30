"""Regressions found by the 2026-11-30 frontend audit."""

from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")

from playwright.sync_api import sync_playwright  # noqa: E402

from tests.browser_support import live_server, sign_in  # noqa: E402
from tests.conftest import FakeResponse  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def template(name):
    return (ROOT / "src" / "templates" / name).read_text(encoding="utf-8")


# --- Chunk 1: security and data correctness ---------------------------------


def test_qr_base64_is_escaped_before_innerHTML():
    assert "U.esc(res.qr_base64)" in template("dashboard.html")


def test_id_interpolations_in_html_attributes_are_escaped():
    checks = {
        "booking.html": '''data-vtype="' + t.vehicle_type_id + '"''',
        "admin_slots.html": '''data-slot="' + s.slot_id + '"''',
        "super_admin_infrastructure.html": '''value="' + f.floor_id + '"''',
    }
    for name, unsafe in checks.items():
        assert unsafe not in template(name), name


def test_admin_dashboard_has_no_mojibake_placeholders():
    assert "â€" not in template("admin_dashboard.html")


def test_audit_error_message_is_not_double_escaped():
    assert "U.emptyRow(5, U.esc(err.message))" not in template("super_admin_system.html")


def test_orphan_super_admin_data_template_is_removed():
    assert not (ROOT / "src" / "templates" / "super_admin_data.html").exists()


def test_analytics_heatmap_slots_are_not_fake_buttons():
    for name in ("admin_analytics.html", "super_admin_analytics.html"):
        assert '<button type="button" class="slot ' not in template(name), name


@pytest.fixture(scope="module")
def live():
    with live_server(5097) as (url, fake):
        yield url, fake


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        instance = p.chromium.launch()
        yield instance
        instance.close()


def test_admin_revenue_always_shows_grand_total(live, browser):
    url, fake = live
    fake.set("GET", "api/admin/reports/revenue", FakeResponse({
        "floor_revenue": [{"floor_code": "F1", "booking_count": 1,
                           "total_revenue": 100, "net_revenue": 100}],
        "grand_total": 100,
    }))
    page = browser.new_page()
    sign_in(page, url, "admin1")
    page.goto(url + "/admin/analytics")
    page.wait_for_function(
        "document.querySelector('#revenueBox .skeleton') === null")
    assert "Grand total" in page.locator("#revenueBox").inner_text()
    page.close()


def test_super_admin_revenue_without_vehicle_type_still_renders_daily_chart(live, browser):
    url, fake = live
    fake.set("GET", "api/super-admin/analytics/revenue", FakeResponse({
        "by_floor": [], "by_day": [{"day": "2026-11-30", "amount": 50}],
    }))
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    sign_in(page, url, "superadmin")
    page.goto(url + "/super-admin/analytics")
    page.wait_for_function(
        "document.querySelector('#typeBox .skeleton') === null")
    assert "text-red-600" not in page.locator("#floorBox").inner_html()
    assert page.locator("#lineDaily svg").count() == 1
    assert not errors, errors
    page.close()


def test_admin_slots_refresh_does_not_duplicate_vehicle_type_options(live, browser):
    url, fake = live
    fake.set("GET", "api/admin/floors", FakeResponse({"items": [
        {"floor_id": 1, "floor_code": "F1", "floor_status": "OPEN",
         "available_slots": 4, "occupancy_percent": 0},
    ]}))
    fake.set("GET", "api/admin/vehicle-types", FakeResponse({"items": [
        {"vehicle_type_id": 1, "type_name": "Car", "hourly_rate": 20,
         "overstay_rate": 30, "is_active": 1},
        {"vehicle_type_id": 2, "type_name": "Bike", "hourly_rate": 10,
         "overstay_rate": 15, "is_active": 1},
    ]}))
    page = browser.new_page()
    sign_in(page, url, "admin1")
    page.goto(url + "/admin/slots")
    page.wait_for_function(
        "document.querySelectorAll('#typeFilter option').length >= 2")
    before = page.locator("#typeFilter option").count()
    page.click("#refreshBtn")
    page.wait_for_timeout(300)
    assert page.locator("#typeFilter option").count() == before
    page.close()


def test_admin_slots_floor_failure_replaces_stale_grid(live, browser):
    url, fake = live
    fake.set("GET", "api/admin/floors", FakeResponse({"items": [
        {"floor_id": 1, "floor_code": "F1", "floor_status": "OPEN",
         "available_slots": 4, "occupancy_percent": 0},
    ]}))
    page = browser.new_page()
    sign_in(page, url, "admin1")
    page.goto(url + "/admin/slots")
    page.wait_for_function(
        "document.querySelectorAll('#floorSelect option').length > 0")
    fake.set("GET", "api/admin/slots", FakeResponse(
        {"error": "ORDS unavailable", "code": 502}, status_code=502))
    page.select_option("#floorSelect", "1")
    page.wait_for_function(
        "document.getElementById('slotGrid').textContent.includes('Unable')")
    assert "data-slot=" not in page.locator("#slotGrid").inner_html()
    page.close()

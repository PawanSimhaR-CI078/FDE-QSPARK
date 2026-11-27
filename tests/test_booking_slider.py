"""Step 4 schedule: dual-handle time range slider."""

from datetime import datetime, timedelta
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")

from playwright.sync_api import sync_playwright  # noqa: E402

from tests.browser_support import live_server, sign_in  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_step4_markup_uses_dual_range_and_time_inputs():
    html = (ROOT / "src/templates/booking.html").read_text(encoding="utf-8")
    for marker in (
        'id="bookDate"', 'id="entryTime"', 'id="exitTime"',
        'id="entryRange"', 'id="exitRange"', 'id="durationLabel"',
        'id="scheduleError"', 'id="timeRangeFill"', 'id="timeRangeTicks"',
    ):
        assert marker in html, marker
    assert 'id="durationHours"' not in html
    assert 'id="startTime"' not in html
    assert html.count('type="range"') == 2
    assert 'step="1800"' in html  # 30-minute time inputs
    assert 'min="300"' in html and 'max="1380"' in html and 'step="30"' in html


def test_css_defines_slider_states():
    css = (ROOT / "src/static/css/app.css").read_text(encoding="utf-8")
    for marker in (
        ".time-range-fill", ".time-range-tick", ".time-range-scale",
        ".time-range-bubble", ".time-range-input:focus-visible",
        ".time-range-input:disabled", ".time-range-input::-webkit-slider-thumb",
        ".time-range-input::-moz-range-thumb",
    ):
        assert marker in css, marker


@pytest.fixture(scope="module")
def base_url():
    with live_server(5097) as (url, _fake):
        yield url


def _open_step4(page, base_url):
    sign_in(page, base_url, "cust1")
    page.goto(base_url + "/booking")
    page.wait_for_selector("[data-vtype]")
    page.locator("[data-vtype]").first.click()
    page.fill("#vehicleNumber", "KA 04 A 2256")
    page.click('[data-next="3"]')
    page.wait_for_selector("[data-slot]:not([disabled])")
    page.locator("[data-slot]:not([disabled])").first.click()
    page.click("#slotNext")
    page.wait_for_selector('[data-panel="4"]:not(.hidden)')


def test_range_and_inputs_stay_in_sync_with_summary_and_review(base_url):
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    with sync_playwright() as p:
        page = p.chromium.launch().new_page()
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        _open_step4(page, base_url)
        page.fill("#bookDate", tomorrow)
        page.locator("#bookDate").dispatch_event("change")
        page.fill("#entryTime", "09:00")
        page.fill("#exitTime", "11:30")

        assert page.input_value("#entryRange") == "540"
        assert page.input_value("#exitRange") == "690"
        assert page.text_content("#durationLabel").strip() == "2 hours 30 minutes"
        assert "09:00" in page.text_content("#previewStart")
        assert "11:30" in page.text_content("#previewEnd")
        assert page.text_content("#previewFare").strip() == "₹50.00"

        page.click('[data-panel="4"] [data-next="5"]')
        review = page.text_content("#reviewList")
        assert "09:00" in review and "11:30" in review
        assert "2 hours 30 minutes" in review
        assert errors == [], errors
        page.close()


def test_range_handles_snap_and_never_cross(base_url):
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    with sync_playwright() as p:
        page = p.chromium.launch().new_page()
        _open_step4(page, base_url)
        page.fill("#bookDate", tomorrow)
        page.locator("#bookDate").dispatch_event("change")
        page.fill("#entryTime", "09:07")  # typed value snaps to 09:00
        assert page.input_value("#entryTime") == "09:00"
        page.fill("#exitTime", "11:30")

        entry = page.locator("#entryRange")
        entry.focus()
        entry.press("ArrowRight")
        assert page.input_value("#entryRange") == "570"  # 09:30
        assert page.input_value("#entryTime") == "09:30"

        page.fill("#exitTime", "22:30")
        page.fill("#entryTime", "22:00")
        entry.focus()
        entry.press("ArrowRight")  # would touch exit; must clamp
        assert page.input_value("#entryRange") == "1320"
        assert page.input_value("#entryTime") == "22:00"

        exit_range = page.locator("#exitRange")
        exit_range.focus()
        exit_range.press("ArrowRight")
        assert page.input_value("#exitRange") == "1380"
        assert page.input_value("#exitTime") == "23:00"
        assert page.text_content("#durationLabel").strip() == "1 hour"
        page.close()


def test_today_rejects_past_entry(base_url):
    now = datetime.now()
    if now.hour < 6:
        pytest.skip("05:00 is still in the future at this clock time")
    with sync_playwright() as p:
        page = p.chromium.launch().new_page()
        _open_step4(page, base_url)
        page.fill("#entryTime", "05:00")
        page.click('[data-panel="4"] [data-next="5"]')
        assert page.locator("#scheduleError").is_visible()
        assert "future" in page.text_content("#scheduleError").lower()
        assert page.locator('[data-panel="5"]').is_hidden()
        page.close()


def test_phone_layout_has_no_horizontal_overflow(base_url):
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    with sync_playwright() as p:
        page = p.chromium.launch().new_page(viewport={"width": 390, "height": 844})
        _open_step4(page, base_url)
        page.fill("#bookDate", tomorrow)
        page.locator("#bookDate").dispatch_event("change")
        page.fill("#entryTime", "10:00")
        page.fill("#exitTime", "12:00")
        overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        assert overflow <= 0, overflow
        assert page.locator("#entryRange").is_visible()
        assert page.locator("#exitRange").is_visible()
        assert page.text_content("#durationLabel").strip() == "2 hours"
        page.close()

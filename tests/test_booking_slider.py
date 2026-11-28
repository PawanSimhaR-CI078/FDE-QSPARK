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
    assert 'step="900"' in html  # 15-minute time inputs
    assert 'min="300"' in html and 'max="1380"' in html and 'step="15"' in html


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


def test_entry_drag_into_past_shows_warning(base_url):
    fixed = datetime.now().replace(hour=14, minute=0, second=0, microsecond=0)
    with sync_playwright() as p:
        page = p.chromium.launch().new_page()
        page.clock.install(time=fixed)
        _open_step4(page, base_url)
        assert page.input_value("#entryTime") == "14:00"
        box = page.locator("#entryRange").bounding_box()
        value = int(page.input_value("#entryRange"))
        x = box["x"] + 12 + (value - 300) / 1080 * (box["width"] - 24)
        y = box["y"] + box["height"] / 2
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x - 100, y, steps=12)
        page.mouse.up()
        toast = page.locator("#toastRegion")
        assert toast.is_visible()
        assert "cannot be in the past" in toast.text_content().lower()
        assert page.input_value("#entryTime") == "14:00"
        assert toast.locator("div").count() == 1
        page.close()


def test_thumb_centres_align_with_track(base_url):
    with sync_playwright() as p:
        page = p.chromium.launch().new_page()
        _open_step4(page, base_url)
        track = page.locator("#timeRangeTrack").bounding_box()
        for range_id in ("entryRange", "exitRange"):
            box = page.locator("#" + range_id).bounding_box()
            thumb_centre = box["y"] + box["height"] / 2
            track_centre = track["y"] + track["height"] / 2
            assert abs(thumb_centre - track_centre) <= 2, (range_id, thumb_centre, track_centre)
        page.close()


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
        page.fill("#entryTime", "09:08")  # typed value snaps to 09:15
        assert page.input_value("#entryTime") == "09:15"
        assert page.input_value("#entryRange") == "555"
        page.fill("#exitTime", "11:32")  # snaps to 11:30
        assert page.input_value("#exitTime") == "11:30"

        entry = page.locator("#entryRange")
        entry.focus()
        entry.press("ArrowRight")
        assert page.input_value("#entryRange") == "570"  # 09:30
        assert page.input_value("#entryTime") == "09:30"

        page.fill("#exitTime", "17:30")
        page.fill("#entryTime", "17:15")
        entry.focus()
        entry.press("ArrowRight")  # would touch exit; must clamp
        assert page.input_value("#entryRange") == "1035"
        assert page.input_value("#entryTime") == "17:15"

        exit_range = page.locator("#exitRange")
        exit_range.focus()
        exit_range.press("ArrowRight")
        assert page.input_value("#exitRange") == "1065"
        assert page.input_value("#exitTime") == "17:45"
        assert page.text_content("#durationLabel").strip() == "30 minutes"
        page.close()


def test_today_rejects_past_entry(base_url):
    now = datetime.now().replace(hour=14, minute=0, second=0, microsecond=0)
    with sync_playwright() as p:
        page = p.chromium.launch().new_page()
        page.clock.install(time=now)
        _open_step4(page, base_url)
        page.fill("#bookDate", now.strftime("%Y-%m-%d"))
        page.locator("#bookDate").dispatch_event("change")
        page.fill("#entryTime", "05:00")
        page.click('[data-panel="4"] [data-next="5"]')
        assert page.locator("#scheduleError").is_visible()
        assert "future" in page.text_content("#scheduleError").lower()
        assert page.locator('[data-panel="5"]').is_hidden()
        page.close()


def test_late_evening_defaults_to_tomorrow_so_entry_stays_draggable(base_url):
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    with sync_playwright() as p:
        page = p.chromium.launch().new_page(viewport={"width": 1280, "height": 900})
        page.clock.install(time=datetime.now().replace(hour=23, minute=30, second=0, microsecond=0))
        _open_step4(page, base_url)
        assert page.input_value("#bookDate") == tomorrow
        assert page.input_value("#entryTime") == "09:00"
        box = page.locator("#entryRange").bounding_box()
        value = int(page.input_value("#entryRange"))
        x = box["x"] + 12 + (value - 300) / 1080 * (box["width"] - 24)
        y = box["y"] + box["height"] / 2
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + 80, y, steps=12)
        page.mouse.up()
        assert page.input_value("#entryTime") != "09:00"
        page.fill("#bookDate", datetime.now().strftime("%Y-%m-%d"))
        page.locator("#bookDate").dispatch_event("change")
        assert page.input_value("#bookDate") == tomorrow
        page.close()


def test_touch_drag_moves_both_handles(base_url):
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        page = context.new_page()
        _open_step4(page, base_url)
        page.fill("#bookDate", tomorrow)
        page.locator("#bookDate").dispatch_event("change")
        page.fill("#entryTime", "09:00")
        page.fill("#exitTime", "17:00")
        cdp = context.new_cdp_session(page)

        def touch_drag(range_id, delta):
            box = page.locator("#" + range_id).bounding_box()
            value = int(page.input_value("#" + range_id))
            pct = (value - 300) / 1080
            x = box["x"] + 12 + pct * (box["width"] - 24)
            y = box["y"] + box["height"] / 2
            cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
            for step in range(1, 13):
                cdp.send("Input.dispatchTouchEvent", {
                    "type": "touchMove", "touchPoints": [{"x": x + delta * step / 12, "y": y}],
                })
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})

        touch_drag("entryRange", 60)
        entry_after = page.input_value("#entryTime")
        touch_drag("exitRange", -60)
        exit_after = page.input_value("#exitTime")
        assert entry_after != "09:00", "touch drag did not move entry: " + entry_after
        assert exit_after != "17:00", "touch drag did not move exit: " + exit_after
        browser.close()


@pytest.mark.parametrize("engine", ["chromium", "firefox", "webkit"])
def test_dragging_entry_thumb_moves_entry_time(base_url, engine):
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    with sync_playwright() as p:
        page = getattr(p, engine).launch().new_page(viewport={"width": 1280, "height": 900})
        _open_step4(page, base_url)
        page.fill("#bookDate", tomorrow)
        page.locator("#bookDate").dispatch_event("change")
        page.fill("#entryTime", "09:00")
        page.fill("#exitTime", "17:00")

        def drag(range_id, delta):
            box = page.locator("#" + range_id).bounding_box()
            value = int(page.input_value("#" + range_id))
            pct = (value - 300) / 1080
            x = box["x"] + 12 + pct * (box["width"] - 24)
            y = box["y"] + box["height"] / 2
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x + delta, y, steps=12)
            page.mouse.up()

        drag("entryRange", 80)
        assert page.input_value("#entryTime") != "09:00", "entry thumb did not move"
        assert int(page.input_value("#entryRange")) > 540

        page.fill("#exitTime", "17:30")
        page.fill("#entryTime", "17:00")
        drag("entryRange", -80)
        close_gap_entry = page.input_value("#entryTime")
        assert close_gap_entry != "17:00", "entry thumb did not move at minimum gap: " + close_gap_entry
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

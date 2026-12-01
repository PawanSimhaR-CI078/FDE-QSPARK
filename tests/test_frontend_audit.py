"""Regressions found by the 2026-11-30 frontend audit."""

import json
import re
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")

from playwright.sync_api import sync_playwright  # noqa: E402

from tests.browser_support import live_server, sign_in  # noqa: E402
from tests.conftest import FakeResponse, TEST_PASSWORD  # noqa: E402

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
    with live_server(5098) as (url, fake):
        yield url, fake


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        instance = p.chromium.launch()
        yield instance
        instance.close()


@pytest.fixture(autouse=True)
def _isolate_overrides(request):
    if "live" not in request.fixturenames:
        yield
        return
    _, fake = request.getfixturevalue("live")
    fake.responses.clear()
    yield
    fake.responses.clear()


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


def test_super_admin_analytics_exposes_both_revenue_downloads():
    text = template("super_admin_analytics.html")
    assert 'data-download="/api/admin/reports/revenue-download"' in text
    assert 'data-download="/api/admin/reports/revenue-download.pdf"' in text
    assert "Download Word (.docx)" in text
    assert "Download PDF" in text
    assert "QS.download" in text
    assert "aria-busy" in text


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
    page.wait_for_selector("#lineDaily svg")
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
    page.wait_for_selector("#typeFilter option:nth-child(3)", state="attached")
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


# --- Chunk 2: touch targets, spacing and overflow ---------------------------


def css(name):
    return (ROOT / "src" / "static" / "css" / name).read_text(encoding="utf-8")


def test_coarse_pointer_rule_enlarges_controls():
    block = css("app.css").split("@media (pointer: coarse) {", 1)[1].split("\n}", 1)[0]
    for selector in (".btn", ".btn-sm", ".input", ".select"):
        assert selector in block, selector
    assert "min-height: 44px" in block


def test_permission_switch_has_a_44px_hit_area():
    block = css("app.css").split("@media (pointer: coarse) {", 1)[1].split("\n}", 1)[0]
    assert ".switch input" in block
    assert "inset: -11px -3px" in block


def test_slot_grid_gap_meets_touch_spacing():
    assert ".slot-grid" in css("app.css")
    grid = [line for line in css("app.css").splitlines() if ".slot-grid" in line][0]
    assert "gap: 8px" in grid


def test_row_action_cells_wrap_with_gap():
    for name in ("my_bookings.html", "admin_customers.html", "admin_master.html",
                 "super_admin_infrastructure.html"):
        text = template(name)
        assert "text-right whitespace-nowrap" not in text, name
        assert "flex flex-wrap justify-center gap-2" in text, name


def test_all_table_cells_are_center_aligned():
    stylesheet = css("app.css")
    header = stylesheet.split(".table th {", 1)[1].split("\n}", 1)[0]
    cell = stylesheet.split(".table td {", 1)[1].split("\n}", 1)[0]
    assert "text-align: center" in header
    assert "text-align: center" in cell

    right_aligned = re.compile(r"<t[hd][^>]*class=\"[^\"]*\btext-right\b")
    for path in (ROOT / "src" / "templates").glob("*.html"):
        text = path.read_text(encoding="utf-8")
        assert not right_aligned.search(text), path.name


def test_long_profile_email_can_wrap():
    assert "overflow-wrap:anywhere" in template("profile.html")


def test_wallet_date_filters_have_no_fixed_32px_height():
    text = template("wallet.html")
    assert "height:32px" not in text
    assert "id=\"dateFrom\"" in text and "id=\"dateTo\"" in text


def test_admin_slots_tooltip_is_clamped_to_the_viewport():
    text = template("admin_slots.html")
    assert "Math.max(8," in text
    assert "window.innerWidth - tw - 8" in text


def test_login_controls_meet_44px_under_touch(live, browser):
    url, _ = live
    context = browser.new_context(viewport={"width": 375, "height": 720},
                                  has_touch=True, is_mobile=True)
    page = context.new_page()
    page.goto(url + "/login")
    for selector in ("#loginBtn", "#togglePw"):
        box = page.locator(selector).bounding_box()
        assert box is not None and box["height"] >= 44, (selector, box)
    context.close()


@pytest.mark.parametrize("username", ("cust1", "admin1", "superadmin"))
def test_mobile_nav_opens_for_each_role(live, browser, username):
    url, _ = live
    context = browser.new_context(viewport={"width": 375, "height": 812})
    page = context.new_page()
    sign_in(page, url, username)
    toggle = page.locator("#navMore")
    sidebar = page.locator("#sidebar")
    assert sidebar.evaluate("el => el.getBoundingClientRect().left < 0")
    toggle.click()
    assert "is-open" in (sidebar.get_attribute("class") or "")
    assert toggle.get_attribute("aria-expanded") == "true"
    page.locator('#sidebar a[href="/wallet"]').click()
    page.wait_for_load_state("networkidle")
    assert page.url.endswith("/wallet")
    assert "is-open" not in (sidebar.get_attribute("class") or "")
    context.close()


def test_slot_tooltip_and_page_fit_at_320px(live, browser):
    url, fake = live
    fake.set("GET", "api/admin/floors", FakeResponse({"items": [{
        "floor_id": 1, "floor_code": "F1", "floor_status": "OPEN",
        "available_slots": 1, "occupancy_percent": 0,
    }]}))
    fake.set("GET", "api/admin/slots", FakeResponse({"items": [{
        "slot_id": 11, "slot_number": "F1-01", "status": "OCCUPIED",
        "control_status": "ACTIVE", "vehicle_type": "Car", "floor_code": "F1",
        "occupant": {"full_name": "A very long customer name for tooltip",
                     "vehicle_number": "KA01AB1234", "booking_reference": "QS-AUDIT",
                     "booking_status": "CONFIRMED", "entry_time": "2026-11-30T10:00:00",
                     "booked_until": "2026-11-30T12:00:00"},
    }]}))
    context = browser.new_context(viewport={"width": 320, "height": 640})
    page = context.new_page()
    sign_in(page, url, "admin1")
    page.goto(url + "/admin/slots")
    page.wait_for_selector("[data-slot]")
    page.hover("[data-slot]")
    box = page.locator("#slotTooltip").bounding_box()
    assert box is not None
    assert box["x"] >= 0 and box["y"] >= 0
    assert box["x"] + box["width"] <= 320
    assert box["y"] + box["height"] <= 640
    overflow = page.evaluate(
        "document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert overflow <= 1, overflow
    context.close()


# --- Chunk 3: component error states and fixture coverage --------------------


def _force_502(fake, tail, method="GET"):
    fake.set(method, tail, FakeResponse(
        {"error": "ORDS unavailable", "code": 502}, status_code=502))


def test_dashboard_components_show_their_own_errors(live, browser):
    url, fake = live
    for tail in ("api/bookings/my", "api/bookings/wallet/transactions/me",
                 "api/slots/floors"):
        _force_502(fake, tail)
    page = browser.new_page()
    sign_in(page, url, "cust1")
    page.goto(url + "/dashboard")
    page.wait_for_load_state("networkidle")
    for selector, text in (("#activeList", "Unable to load bookings"),
                           ("#txBody", "Unable to load wallet activity"),
                           ("#floorList", "Unable to load floor availability")):
        page.wait_for_function(
            "(args) => document.querySelector(args[0]).textContent.includes(args[1])",
            arg=[selector, text])
    page.close()


def test_admin_dashboard_clears_both_tables_on_booking_error(live, browser):
    url, fake = live
    _force_502(fake, "api/admin/bookings")
    page = browser.new_page()
    sign_in(page, url, "admin1")
    page.goto(url + "/admin/dashboard")
    for table_id in ("recentBody", "insideBody"):
        page.wait_for_function(
            "(id) => document.getElementById(id).textContent.includes('Unable')",
            arg=table_id)
    page.close()


def test_admin_master_type_error_state_is_rendered(live, browser):
    url, fake = live
    _force_502(fake, "api/admin/vehicle-types")
    page = browser.new_page()
    sign_in(page, url, "admin1")
    page.goto(url + "/admin/master")
    page.wait_for_function(
        "document.getElementById('typeRows').textContent.includes('Unable')")
    page.close()


def test_super_admin_dashboard_shows_component_errors(live, browser):
    url, fake = live
    for tail in ("api/super-admin/analytics/floor-heatmap",
                 "api/super-admin/analytics/revenue",
                 "api/super-admin/analytics/overtime"):
        _force_502(fake, tail)
    page = browser.new_page()
    sign_in(page, url, "superadmin")
    page.goto(url + "/super-admin/dashboard")
    for selector in ("#heatmapBox", "#revenueBox", "#overtimeRows"):
        page.wait_for_function(
            "(sel) => document.querySelector(sel).textContent.includes('Unable')",
            arg=selector)
    page.close()


def test_profile_save_error_is_visible(live, browser):
    url, fake = live
    _force_502(fake, "api/auth/me", method="PATCH")
    page = browser.new_page()
    sign_in(page, url, "cust1")
    page.goto(url + "/profile")
    page.wait_for_selector("#profileError", state="hidden")
    page.fill("#fullName", "Audited Customer")
    page.fill("#phone", "9876543210")
    page.click("#saveBtn")
    page.wait_for_selector("#profileError:not(.hidden)")
    assert "ORDS unavailable" in page.text_content("#profileError")
    page.close()


def test_browser_fixture_renders_seeded_rows(live, browser):
    url, _ = live
    for username, path, reference in (
        ("cust1", "/bookings/my", "QS-SEED-1"),
        ("admin1", "/admin/bookings", "QS-SEED-2"),
    ):
        page = browser.new_page()
        sign_in(page, url, username)
        page.goto(url + path)
        page.get_by_text(reference).wait_for()
        page.close()


# --- Chunk 4: design tokens and dead code ------------------------------------


def test_templates_have_no_inline_hex_colours():
    pattern = re.compile(r"#[0-9a-fA-F]{3,8}\b")
    offenders = {}
    for path in (ROOT / "src" / "templates").glob("*.html"):
        found = pattern.findall(path.read_text(encoding="utf-8"))
        if found:
            offenders[path.name] = found
    assert not offenders, offenders


def test_dead_css_classes_are_removed():
    assert "flex-shrink-1" not in template("admin_slots.html")
    assert "nav-ctrl-clock" not in template("base.html")


def test_step_up_dialog_submits_on_enter(live, browser):
    url, fake = live
    fake.set("PATCH", "api/system/super-admin/system/status",
             FakeResponse({"system_status": "OFFLINE"}))
    page = browser.new_page()
    sign_in(page, url, "superadmin")
    page.goto(url + "/super-admin/system")
    page.wait_for_load_state("networkidle")
    page.click("#toggleBtn")
    page.wait_for_selector("#stepUpDialog[open]")
    page.fill("#stepUpWord", "OFFLINE")
    page.fill("#stepUpPassword", TEST_PASSWORD)
    page.press("#stepUpPassword", "Enter")
    page.wait_for_function("!document.getElementById('stepUpDialog').open")
    page.wait_for_timeout(800)
    page.wait_for_function(
        "document.getElementById('statusBadge').textContent === 'OFFLINE'")
    page.close()


def test_shared_login_webp_background(live, browser):
    url, _ = live
    page = browser.new_page()
    page.goto(url + "/login")
    login_bg = page.locator(".login-page").evaluate(
        "el => getComputedStyle(el).backgroundImage")
    assert "Login.webp" in login_bg

    sign_in(page, url, "cust1")
    body = page.locator("body")
    assert "app-page" in (body.get_attribute("class") or "")
    style = body.evaluate("""el => {
        const s = getComputedStyle(el);
        return {
            image: s.backgroundImage,
            attachment: s.backgroundAttachment,
            size: s.backgroundSize,
            position: s.backgroundPosition
        };
    }""")
    assert "Login.webp" in style["image"]
    assert "linear-gradient" in style["image"]
    assert all(v == "fixed" for v in style["attachment"].split(", "))
    assert all(v == "cover" for v in style["size"].split(", "))
    assert all(v == "50% 50%" for v in style["position"].split(", "))
    assert page.request.get(url + "/static/images/Login.webp").status == 200
    page.close()

    mobile = browser.new_context(viewport={"width": 375, "height": 720})
    mobile_page = mobile.new_page()
    sign_in(mobile_page, url, "cust1")
    mobile_attachment = mobile_page.locator("body").evaluate(
        "el => getComputedStyle(el).backgroundAttachment")
    assert all(v == "scroll" for v in mobile_attachment.split(", "))
    mobile.close()


def test_sidebar_close_control_is_left_chevron_and_works(live, browser):
    url, _ = live
    desktop = browser.new_context(viewport={"width": 1366, "height": 768})
    page = desktop.new_page()
    sign_in(page, url, "superadmin")
    assert page.locator("#sidebarClose").is_hidden()
    collapse = page.locator("#sidebarCollapse")
    assert collapse.is_visible()
    assert "chevron_left" in collapse.inner_text()
    collapse.click()
    assert page.locator("#sidebar").evaluate(
        "el => el.classList.contains('is-collapsed')")
    page.locator("#sidebarBrand").hover()
    collapse.click()
    assert not page.locator("#sidebar").evaluate(
        "el => el.classList.contains('is-collapsed')")
    desktop.close()

    mobile = browser.new_context(viewport={"width": 390, "height": 844})
    mobile_page = mobile.new_page()
    sign_in(mobile_page, url, "cust1")
    mobile_page.locator("#navMore").click()
    assert mobile_page.locator("#sidebar").evaluate(
        "el => el.classList.contains('is-open')")
    close = mobile_page.locator("#sidebarClose")
    assert close.is_visible()
    assert "chevron_left" in close.inner_text()
    close.click()
    assert not mobile_page.locator("#sidebar").evaluate(
        "el => el.classList.contains('is-open')")
    mobile.close()


def test_admin_dashboard_floor_bar_covers_inactive_slots_in_business_order(live, browser):
    url, _ = live
    floors = [
        {"floor_code": "B1", "floor_status": "OPEN", "total_slots": 64,
         "available_slots": 44, "reserved_slots": 16, "occupied_slots": 2,
         "maintenance_slots": 1},
        {"floor_code": "B2", "floor_status": "OPEN", "total_slots": 64,
         "available_slots": 59, "reserved_slots": 5, "occupied_slots": 0,
         "maintenance_slots": 0},
        {"floor_code": "B3", "floor_status": "OPEN", "total_slots": 64,
         "available_slots": 53, "reserved_slots": 11, "occupied_slots": 0,
         "maintenance_slots": 0},
        {"floor_code": "B4", "floor_status": "OPEN", "total_slots": 64,
         "available_slots": 53, "reserved_slots": 11, "occupied_slots": 0,
         "maintenance_slots": 0},
    ]
    page = browser.new_page()
    sign_in(page, url, "admin1")
    page.route("**/api/admin/floors", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps({"items": floors})))
    page.goto(url + "/admin/dashboard")
    page.wait_for_function(
        "document.querySelectorAll('#floorBox .bar-track').length === 4")

    state = page.locator("#floorBox").evaluate("""el => ({
        labels: Array.from(el.querySelectorAll('.bar-track')).map(
            t => t.previousElementSibling.querySelector('span').textContent.trim().split(' ')[0]),
        widths: Array.from(el.querySelectorAll('.bar-track')[0].querySelectorAll('span'))
            .map(s => parseFloat(s.style.width)),
        legend: el.textContent
    })""")
    assert state["labels"] == ["B1", "B2", "B3", "B4"]
    assert len(state["widths"]) == 5
    assert state["widths"][-1] > 0
    assert abs(sum(state["widths"]) - 100) < 0.1
    assert "Inactive/other" in state["legend"]
    page.close()


def test_write_backend_button_uses_danger_style():
    html = template("super_admin_system.html")
    assert re.search(
        r'<button class="([^"]*btn-danger[^"]*)"[^>]*id="backendBtn"', html), \
        "write-backend toggle must use btn-danger"


def test_customer_status_filter_groups_blocked_with_pending(live, browser):
    url, _ = live
    users = [
        {"user_id": 1, "full_name": "Active one", "phone": "1111111111",
         "username": "a1", "role": "CUSTOMER", "account_status": "ACTIVE",
         "wallet_balance": 100.0},
        {"user_id": 2, "full_name": "Pending one", "phone": "2222222222",
         "username": "p1", "role": "CUSTOMER", "account_status": "PENDING",
         "wallet_balance": 0.0},
        {"user_id": 3, "full_name": "Blocked one", "phone": "3333333333",
         "username": "b1", "role": "CUSTOMER", "account_status": "BLOCKED",
         "wallet_balance": 50.0},
        {"user_id": 4, "full_name": "Deleted one", "phone": "4444444444",
         "username": "d1", "role": "CUSTOMER", "account_status": "DELETED",
         "wallet_balance": 0.0},
    ]
    page = browser.new_page()
    sign_in(page, url, "admin1")
    page.route("**/api/admin/users", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps({"items": users})))
    page.goto(url + "/admin/customers")
    page.wait_for_function(
        "document.getElementById('rows').textContent.includes('Active one')")

    options = page.locator("#statusFilter option").evaluate_all(
        "els => els.map(el => el.value)")
    assert options == ["", "ACTIVE", "PENDING", "DELETED"]
    assert page.locator("#rows tr td:first-child").all_inner_texts() == [
        "Active one", "Pending one", "Blocked one", "Deleted one"]

    page.select_option("#statusFilter", "PENDING")
    assert page.locator("#rows tr td:first-child").all_inner_texts() == [
        "Pending one", "Blocked one"]
    page.close()

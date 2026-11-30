"""End-to-end browser smoke tests against an isolated fake-ORDS live server."""

import pytest

pytest.importorskip("playwright.sync_api")

from playwright.sync_api import sync_playwright  # noqa: E402

from tests.browser_support import LANDING, live_server, sign_in  # noqa: E402


@pytest.fixture(scope="module")
def base_url():
    with live_server(5099) as (url, _fake):
        yield url


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        instance = p.chromium.launch()
        yield instance
        instance.close()


def test_landing_page_renders_for_anonymous_visitor(base_url, browser):
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(base_url + "/")
    assert "QSPARK" in page.title()
    assert page.locator("text=Smart Parking. Smarter Journeys.").count() > 0
    assert not errors, errors
    page.close()


@pytest.mark.parametrize("username", ["cust1", "admin1", "superadmin"])
def test_login_lands_on_dashboard_for_every_role(base_url, browser, username):
    page = browser.new_page()
    sign_in(page, base_url, username)
    assert page.url.endswith(LANDING[username])
    assert "QSPARK" in page.title()
    page.close()


def test_booking_wizard_loads_vehicle_types_and_slots(base_url, browser):
    page = browser.new_page()
    sign_in(page, base_url, "cust1")
    page.goto(base_url + "/booking")
    page.wait_for_selector("[data-vtype]")
    assert page.locator("[data-vtype]").count() > 0
    page.locator("[data-vtype]").first.click()
    page.fill("#vehicleNumber", "KA 04 A 2256")
    page.click('[data-next="3"]')
    page.wait_for_selector("[data-slot]")
    assert page.locator("[data-slot]:not([disabled])").count() > 0
    page.close()


def test_super_admin_system_page_reads_live_controls(base_url, browser):
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    sign_in(page, base_url, "superadmin")
    page.goto(base_url + "/super-admin/system")
    page.wait_for_function(
        "document.getElementById('backendBadge').textContent.includes('ORDS')")
    page.wait_for_function(
        "!document.getElementById('auditRows').textContent.includes('Loading')")
    assert not errors, errors
    page.close()


def test_admin_configuration_tables_stay_tabular_at_desktop_width(base_url, browser):
    page = browser.new_page(viewport={"width": 1000, "height": 700})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    sign_in(page, base_url, "admin1")
    page.goto(base_url + "/admin/master")
    page.wait_for_function(
        "!document.getElementById('typeRows').textContent.includes('Loading')")
    displays = page.eval_on_selector_all(
        ".table-wrap .table", "els => els.map(el => getComputedStyle(el).display)")
    assert displays == ["table", "table"], displays
    assert not errors, errors
    page.close()

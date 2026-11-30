"""Accessibility tests: axe-core over the landing page and all 18 app pages."""

import pytest

pytest.importorskip("axe_playwright_python")
pytest.importorskip("playwright.sync_api")

from axe_playwright_python.sync_playwright import Axe  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.browser_support import PAGES, live_server, sign_in  # noqa: E402


@pytest.fixture(scope="module")
def base_url():
    with live_server(5096) as (url, _fake):
        yield url


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        instance = p.chromium.launch()
        yield instance
        instance.close()


def _violations(axe, page):
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(200)
    return axe.run(page).response.get("violations", [])


def test_landing_page_has_no_accessibility_violations(base_url, browser):
    axe = Axe()
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.goto(base_url + "/")
    failures = [
        f"{v['id']} [{v['impact']}] ({len(v['nodes'])} nodes)"
        for v in _violations(axe, page)
    ]
    page.close()
    assert not failures, "Landing page axe violations:\n" + "\n".join(failures)


def test_all_authenticated_pages_have_no_accessibility_violations(base_url, browser):
    axe = Axe()
    failures = []
    for username, paths in PAGES.items():
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        sign_in(page, base_url, username)
        for path in paths:
            page.goto(base_url + path)
            for violation in _violations(axe, page):
                failures.append(
                    f"{username} {path}: [{violation['impact']}] {violation['id']} "
                    f"({len(violation['nodes'])} nodes)")
        context.close()
    assert not failures, "axe violations:\n" + "\n".join(failures)


def test_open_dialogs_have_no_accessibility_violations(base_url, browser):
    axe = Axe()
    failures = []
    cases = (
        ("cust1", "/bookings/my"),
        ("admin1", "/admin/customers"),
        ("admin1", "/admin/master"),
        ("superadmin", "/super-admin/infrastructure"),
        ("superadmin", "/super-admin/system"),
    )
    for username, path in cases:
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        sign_in(page, base_url, username)
        page.goto(base_url + path)
        _violations(axe, page)
        ids = page.locator("dialog").evaluate_all("els => els.map(e => e.id).filter(Boolean)")
        for dialog_id in ids:
            page.evaluate("id => document.getElementById(id).showModal()", dialog_id)
            for violation in _violations(axe, page):
                failures.append(
                    f"{username} {path} #{dialog_id}: [{violation['impact']}] "
                    f"{violation['id']} ({len(violation['nodes'])} nodes)")
            page.evaluate("id => document.getElementById(id).close()", dialog_id)
        context.close()
    assert not failures, "open-dialog axe violations:\n" + "\n".join(failures)

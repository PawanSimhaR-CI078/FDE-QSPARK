"""Every role lands on /dashboard after sign-in and sees the welcome greeting."""

import pytest

from src.core import rbac

pytest.importorskip("playwright.sync_api")

from playwright.sync_api import sync_playwright  # noqa: E402

from tests.browser_support import live_server  # noqa: E402
from tests.conftest import TEST_PASSWORD  # noqa: E402

ROLES = ["CUSTOMER", "ADMIN", "SUPER_ADMIN"]
USERS = ["cust1", "admin1", "superadmin"]


@pytest.mark.parametrize("role", ROLES)
def test_landing_path_is_dashboard_for_every_role(monkeypatch, role):
    monkeypatch.setattr(rbac, "load", lambda force=False: {})
    assert rbac.landing_path(role) == "/dashboard"


@pytest.fixture(scope="module")
def base_url():
    with live_server(5094) as (url, _fake):
        yield url


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        instance = p.chromium.launch()
        yield instance
        instance.close()


@pytest.mark.parametrize("username", USERS)
def test_login_lands_on_dashboard_with_welcome(base_url, browser, username):
    page = browser.new_page()
    page.goto(base_url + "/login")
    page.fill("#username", username)
    page.fill("#password", TEST_PASSWORD)
    page.click("#loginBtn")
    page.wait_for_url("**/dashboard", timeout=8000)
    assert "Welcome back," in page.locator("h1.page-title").inner_text()
    assert "Test" in page.locator("h1.page-title").inner_text()
    page.close()

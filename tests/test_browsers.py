"""Cross-engine checks: login, booking wizard, responsive layout."""

import pytest

pytest.importorskip("playwright.sync_api")

from playwright.sync_api import sync_playwright  # noqa: E402

from tests.browser_support import LANDING, live_server, sign_in  # noqa: E402

ENGINES = ["chromium", "firefox", "webkit"]


@pytest.fixture(scope="module")
def base_url():
    with live_server(5095) as (url, _fake):
        yield url


@pytest.mark.parametrize("engine", ENGINES)
def test_login_booking_and_responsive_layout(base_url, engine):
    with sync_playwright() as p:
        browser = getattr(p, engine).launch()
        try:
            for username in ("cust1", "admin1", "superadmin"):
                context = browser.new_context(viewport={"width": 1280, "height": 900})
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                sign_in(page, base_url, username)
                assert "QSPARK" in page.title()
                assert page.url.endswith(LANDING[username])

                page.goto(base_url + "/booking")
                page.wait_for_selector("[data-vtype]")
                assert page.locator("[data-vtype]").count() > 0

                for width in (320, 1440):
                    page.set_viewport_size({"width": width, "height": 900})
                    page.goto(base_url + "/dashboard")
                    page.wait_for_load_state("networkidle")
                    overflow = page.evaluate(
                        "() => document.documentElement.scrollWidth > "
                        "document.documentElement.clientWidth + 1")
                    assert not overflow, f"{engine} {username} overflows at {width}px"
                assert not errors, errors
                context.close()
        finally:
            browser.close()

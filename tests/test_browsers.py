"""Cross-engine checks: login, booking wizard, responsive layout."""

import pytest

pytest.importorskip("playwright.sync_api")

from playwright.sync_api import sync_playwright  # noqa: E402

from tests.browser_support import LANDING, live_server, sign_in  # noqa: E402
from tests.conftest import FakeResponse  # noqa: E402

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


@pytest.mark.parametrize("engine", ENGINES)
def test_mobile_navigation_and_fluid_widths(base_url, engine):
    with sync_playwright() as p:
        browser = getattr(p, engine).launch()
        try:
            context = browser.new_context(viewport={"width": 375, "height": 812})
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            sign_in(page, base_url, "cust1")

            toggle = page.locator("#navMore")
            sidebar = page.locator("#sidebar")
            backdrop = page.locator("#sidebarBackdrop")
            assert toggle.is_visible(), f"{engine}: mobile menu button missing"
            assert sidebar.evaluate("el => el.getBoundingClientRect().left < 0")

            toggle.click()
            assert "is-open" in (sidebar.get_attribute("class") or "")
            assert backdrop.is_visible()
            assert toggle.get_attribute("aria-expanded") == "true"
            page.wait_for_function(
                "() => document.getElementById('sidebar').getBoundingClientRect().left >= 0")

            page.keyboard.press("Escape")
            assert "is-open" not in (sidebar.get_attribute("class") or "")
            assert not backdrop.is_visible()

            toggle.click()
            page.locator('#sidebar a[href="/wallet"]').click()
            page.wait_for_load_state("networkidle")
            assert page.url.endswith("/wallet")
            assert "is-open" not in (sidebar.get_attribute("class") or "")

            toggle.click()
            backdrop.click(position={"x": 300, "y": 300})
            assert not backdrop.is_visible()

            for width in (320, 360, 390, 414, 600, 768, 820, 1024, 1280, 1440, 1920):
                page.set_viewport_size({"width": width, "height": 900})
                page.goto(base_url + "/dashboard")
                page.wait_for_load_state("networkidle")
                overflow = page.evaluate(
                    "() => document.documentElement.scrollWidth > "
                    "document.documentElement.clientWidth + 1")
                assert not overflow, f"{engine} cust1 overflows at {width}px"
            assert not errors, errors
            context.close()
        finally:
            browser.close()


@pytest.mark.parametrize("engine", ENGINES)
def test_mobile_brand_and_bottom_tabs(base_url, engine):
    with sync_playwright() as p:
        browser = getattr(p, engine).launch()
        try:
            context = browser.new_context(viewport={"width": 375, "height": 812})
            page = context.new_page()
            sign_in(page, base_url, "cust1")

            brand = page.locator(".topbar-brand")
            tabs = page.locator(".bottom-nav > *")
            sidebar = page.locator("#sidebar")
            more = page.locator("#navMore")
            assert brand.is_visible(), f"{engine}: app brand missing on phone"
            assert "QSPARK" in brand.inner_text()
            assert tabs.count() == 5, f"{engine}: expected four tabs and More"
            assert sidebar.evaluate(
                "el => el.getBoundingClientRect().right <= 0"), f"{engine}: sidebar sliver visible"
            assert not page.locator("#navToggle").is_visible(), f"{engine}: duplicate hamburger on phone"

            more.click()
            assert "is-open" in (sidebar.get_attribute("class") or "")
            page.keyboard.press("Escape")
            assert "is-open" not in (sidebar.get_attribute("class") or "")
            assert more.evaluate("el => el === document.activeElement"), f"{engine}: focus not returned to More"

            for width in (320, 375):
                page.set_viewport_size({"width": width, "height": 812})
                page.goto(base_url + "/dashboard")
                page.wait_for_load_state("networkidle")
                overflow = page.evaluate(
                    "() => document.documentElement.scrollWidth > "
                    "document.documentElement.clientWidth + 1")
                assert not overflow, f"{engine} overflows at {width}px"

            page.set_viewport_size({"width": 1440, "height": 900})
            page.goto(base_url + "/dashboard")
            page.wait_for_load_state("networkidle")
            assert not brand.is_visible(), f"{engine}: brand should be desktop-hidden"
            assert not page.locator(".bottom-nav").is_visible()

            page.set_viewport_size({"width": 820, "height": 900})
            assert page.locator("#navToggle").is_visible(), f"{engine}: tablet needs the hamburger"
            context.close()
        finally:
            browser.close()


@pytest.mark.parametrize("engine", ENGINES)
def test_mobile_tables_are_stacked_cards(base_url, engine):
    with sync_playwright() as p:
        browser = getattr(p, engine).launch()
        try:
            context = browser.new_context(viewport={"width": 375, "height": 812})
            page = context.new_page()
            sign_in(page, base_url, "cust1")
            page.goto(base_url + "/wallet")
            page.wait_for_selector(".table-wrap table thead th")

            page.evaluate("""() => {
                const table = document.querySelector('.table-wrap table');
                const row = document.createElement('tr');
                for (let i = 0; i < table.querySelectorAll('thead th').length; i++) {
                    row.appendChild(document.createElement('td')).textContent = 'x';
                }
                table.querySelector('tbody').appendChild(row);
            }""")
            page.wait_for_function(
                "() => Array.from(document.querySelectorAll('.table-wrap tbody tr:last-child td'))"
                ".every(td => td.dataset.label)")

            labels = page.evaluate("""() => Array.from(
                document.querySelectorAll('.table-wrap tbody tr:last-child td')).map(td => ({
                    before: getComputedStyle(td, '::before').content,
                    display: getComputedStyle(td).display
                }))""")
            assert labels and all(cell["before"] not in ("", "none") for cell in labels)
            assert all(cell["display"] == "block" for cell in labels)

            page.set_viewport_size({"width": 1440, "height": 900})
            page.goto(base_url + "/wallet")
            page.wait_for_load_state("networkidle")
            display = page.evaluate(
                "() => getComputedStyle(document.querySelector('.table-wrap table')).display")
            assert display == "table"
            context.close()
        finally:
            browser.close()


@pytest.mark.parametrize("engine", ENGINES)
def test_mobile_card_header_filters_keep_control_height(base_url, engine):
    with sync_playwright() as p:
        browser = getattr(p, engine).launch()
        try:
            context = browser.new_context(viewport={"width": 320, "height": 812})
            page = context.new_page()
            sign_in(page, base_url, "admin1")
            page.goto(base_url + "/admin/bookings")
            page.wait_for_selector("#filterForm .input")
            page.wait_for_load_state("networkidle")

            metrics = page.evaluate("""() => {
                const heights = selector => Array.from(document.querySelectorAll(selector))
                    .map(e => Math.round(e.getBoundingClientRect().height));
                return {
                    controls: heights('#filterForm .input, #filterForm .select'),
                    fields: heights('#filterForm .field'),
                    form: Math.round(document.querySelector('#filterForm').getBoundingClientRect().height),
                    width: document.documentElement.scrollWidth
                };
            }""")

            assert metrics["controls"] and min(metrics["controls"]) >= 44
            assert metrics["controls"] and max(metrics["controls"]) <= 56
            assert metrics["fields"] and max(metrics["fields"]) <= 80
            assert metrics["form"] < 450
            assert metrics["width"] <= 320
            context.close()
        finally:
            browser.close()


@pytest.mark.parametrize("engine", ENGINES)
def test_mobile_stacked_tables_use_two_columns(base_url, engine):
    with sync_playwright() as p:
        browser = getattr(p, engine).launch()
        try:
            context = browser.new_context(viewport={"width": 375, "height": 812})
            page = context.new_page()
            sign_in(page, base_url, "cust1")
            page.goto(base_url + "/wallet")
            page.wait_for_selector(".table-wrap table thead th")

            page.evaluate("""() => {
                const table = document.querySelector('.table-wrap table');
                const row = document.createElement('tr');
                for (let i = 0; i < 6; i++) {
                    row.appendChild(document.createElement('td')).textContent = 'x';
                }
                table.querySelector('tbody').appendChild(row);
            }""")
            page.wait_for_function(
                "() => Array.from(document.querySelectorAll('.table-wrap tbody tr:last-child td'))"
                ".every(td => td.dataset.label)")

            metrics = page.evaluate("""() => {
                const row = document.querySelector('.table-wrap tbody tr:last-child');
                const cells = Array.from(row.querySelectorAll('td'));
                const head = document.querySelector('.table-wrap table thead');
                const headStyle = getComputedStyle(head);
                return {
                    display: getComputedStyle(row).display,
                    columns: getComputedStyle(row).gridTemplateColumns.trim().split(/\\s+/).filter(Boolean).length,
                    labels: cells.map(td => getComputedStyle(td, '::before').content),
                    labelDisplays: cells.map(td => getComputedStyle(td, '::before').display),
                    thead: {display: headStyle.display, visibility: headStyle.visibility, hidden: head.getAttribute('aria-hidden')},
                    height: Math.round(row.getBoundingClientRect().height)
                };
            }""")

            assert metrics["display"] == "grid"
            assert metrics["columns"] == 2
            assert metrics["labels"] and all(label not in ("", "none") for label in metrics["labels"])
            assert all(display != "none" for display in metrics["labelDisplays"])
            assert metrics["thead"]["display"] != "none"
            assert metrics["thead"]["visibility"] != "hidden"
            assert metrics["thead"]["hidden"] != "true"
            assert metrics["height"] < 6 * 46
            context.close()
        finally:
            browser.close()


@pytest.mark.parametrize("engine", ENGINES)
def test_mobile_stats_use_two_columns(base_url, engine):
    with sync_playwright() as p:
        browser = getattr(p, engine).launch()
        try:
            context = browser.new_context(viewport={"width": 320, "height": 812})
            page = context.new_page()
            sign_in(page, base_url, "admin1")
            page.goto(base_url + "/admin/dashboard")
            page.wait_for_selector(".grid-stats .stat")
            page.wait_for_load_state("networkidle")

            metrics = page.evaluate("""() => ({
                columns: getComputedStyle(document.querySelector('.grid-stats'))
                    .gridTemplateColumns.trim().split(/\\s+/).filter(Boolean).length,
                heights: Array.from(document.querySelectorAll('.grid-stats .stat'))
                    .map(e => Math.round(e.getBoundingClientRect().height)),
                overflow: Array.from(document.querySelectorAll('.grid-stats .stat, .grid-stats .stat-label, .grid-stats .stat-value'))
                    .map(e => e.scrollWidth - e.clientWidth),
                width: document.documentElement.scrollWidth
            })""")

            assert metrics["columns"] == 2
            assert metrics["heights"] and max(metrics["heights"]) <= 110
            assert metrics["overflow"] and max(metrics["overflow"]) <= 1
            assert metrics["width"] <= 320
            context.close()
        finally:
            browser.close()


@pytest.mark.parametrize("engine", ENGINES)
def test_admin_users_actions_and_email_fit(engine):
    with live_server(5093) as (url, fake):
        fake.set("GET", "api/super-admin/admins", FakeResponse({"items": [{
            "user_id": 7, "admin_id": "ADM-007", "full_name": "Long Email Admin",
            "phone": "9876543210",
            "email": "verylongemailaddress.for.qspark.parking.management@example.com",
            "username": "longadmin", "role": "ADMIN", "account_status": "ACTIVE",
            "wallet_balance": 100.0,
        }]}))
        with sync_playwright() as p:
            browser = getattr(p, engine).launch()
            try:
                context = browser.new_context(viewport={"width": 320, "height": 812})
                page = context.new_page()
                sign_in(page, url, "superadmin")
                page.goto(url + "/super-admin/admins")
                page.wait_for_selector("#rows .btn")
                page.wait_for_load_state("networkidle")

                metrics = page.evaluate("""() => {
                    const row = document.querySelector('#rows tr');
                    const contact = row.children[1];
                    const email = contact.querySelector('div:last-child');
                    const boxes = Array.from(row.querySelectorAll('td:last-child .btn'))
                        .map(b => b.getBoundingClientRect());
                    let minGap = Infinity;
                    for (let i = 0; i < boxes.length; i++) {
                        for (let j = i + 1; j < boxes.length; j++) {
                            const a = boxes[i], b = boxes[j];
                            const dx = Math.max(0, Math.max(a.left - b.right, b.left - a.right));
                            const dy = Math.max(0, Math.max(a.top - b.bottom, b.top - a.bottom));
                            minGap = Math.min(minGap, Math.hypot(dx, dy));
                        }
                    }
                    return {
                        buttons: boxes.length,
                        minGap: Math.round(minGap),
                        emailOverflow: email.scrollWidth - email.clientWidth,
                        contactOverflow: contact.scrollWidth - contact.clientWidth,
                        rowOverflow: row.scrollWidth - row.clientWidth,
                        docOverflow: document.documentElement.scrollWidth -
                            document.documentElement.clientWidth
                    };
                }""")

                assert metrics["buttons"] >= 4
                assert metrics["minGap"] >= 8
                assert metrics["emailOverflow"] <= 1
                assert metrics["contactOverflow"] <= 1
                assert metrics["rowOverflow"] <= 1
                assert metrics["docOverflow"] <= 1
                context.close()
            finally:
                browser.close()

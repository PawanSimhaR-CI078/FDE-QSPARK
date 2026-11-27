"""Mobile navigation must be reachable: the off-canvas sidebar needs a toggle."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_base_renders_mobile_nav_toggle_and_backdrop():
    html = (ROOT / "src/templates/base.html").read_text(encoding="utf-8")
    assert 'id="navToggle"' in html
    assert 'aria-controls="sidebar"' in html
    assert 'id="sidebarBackdrop"' in html


def test_base_renders_mobile_brand_and_bottom_tabs():
    html = (ROOT / "src/templates/base.html").read_text(encoding="utf-8")
    assert 'class="topbar-brand"' in html
    assert 'class="bottom-nav"' in html
    assert 'id="navMore"' in html
    assert "data-nav-open" in html


def test_css_defines_backdrop_and_toggle():
    css = (ROOT / "src/static/css/app.css").read_text(encoding="utf-8")
    assert ".sidebar-backdrop" in css
    assert ".nav-toggle" in css
    assert ".bottom-nav" in css
    assert ".topbar-brand" in css

"""Unified vertical parking ticket: one fixed-size PNG for display and download."""

import io
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

BOOKING = {
    "booking_reference": "QSP-20261128-093012345678-ABCDEF12",
    "booking_id": 91,
    "user_id": 2,
    "slot_number": "F1-07",
    "floor_code": "F1",
    "vehicle_number": "KA 90 A 5555",
    "vehicle_type": "Car",
    "booked_from": "2026-11-28T09:00:00",
    "booked_until": "2026-11-28T11:30:00",
    "estimated_amount": 50.0,
    "booking_status": "CONFIRMED",
}


def test_renderer_outputs_fixed_size_rounded_png():
    from PIL import Image
    from src.services.ticket_image import HEIGHT, SCALE, WIDTH, render_ticket

    image = Image.open(io.BytesIO(render_ticket(BOOKING, None)))
    assert image.format == "PNG"
    assert image.mode == "RGBA"
    assert image.size == (WIDTH * SCALE, HEIGHT * SCALE)
    assert image.getpixel((0, 0))[3] == 0
    assert image.getpixel((image.width // 2, image.height // 2))[3] == 255


def test_renderer_is_deterministic():
    from src.services.ticket_image import render_ticket

    assert render_ticket(BOOKING, None) == render_ticket(BOOKING, None)


def test_renderer_reflects_booking_values():
    from src.services.ticket_image import render_ticket

    changed = dict(BOOKING, slot_number="B2-19", estimated_amount=999.0)
    assert render_ticket(BOOKING, None) != render_ticket(changed, None)


def test_renderer_handles_long_values_and_all_statuses():
    from PIL import Image
    from src.services.ticket_image import HEIGHT, SCALE, WIDTH, render_ticket

    long_booking = dict(BOOKING, slot_number="B1-VERY-LONG-SLOT-NAME-12345",
                        vehicle_number="MH 99 ZZ 9999 EXTRA LONG",
                        booking_reference="QSP-" + "X" * 80)
    for status in ("CONFIRMED", "COMPLETED", "HELD", "CANCELLED", "EXPIRED"):
        image = Image.open(io.BytesIO(render_ticket(dict(long_booking, booking_status=status), None)))
        assert image.size == (WIDTH * SCALE, HEIGHT * SCALE)


def test_alt_text_carries_every_booking_value():
    from src.services.ticket_image import ticket_alt_text

    text = ticket_alt_text(BOOKING)
    for value in ("QSP-20261128-093012345678-ABCDEF12", "F1-07", "F1",
                  "KA 90 A 5555", "Car", "09:00 AM", "11:30 AM", "50.00", "Confirmed"):
        assert value in text, value


def test_ticket_times_handle_noon_and_midnight():
    from src.services.ticket_image import ticket_alt_text

    text = ticket_alt_text(dict(BOOKING, booked_from="2026-11-28T00:00:00",
                                booked_until="2026-11-28T12:00:00"))
    assert "12:00 AM" in text
    assert "12:00 PM" in text


def test_renderer_uses_the_actual_logo_asset():
    from src.services.ticket_image import LOGO_PATH

    assert LOGO_PATH.name == "logo-dark.webp"
    assert LOGO_PATH.is_file()
    source = (ROOT / "src/services/ticket_image.py").read_text(encoding="utf-8")
    assert "logo-dark.webp" in source
    assert '"QSPARK"' not in source.split("def render_ticket", 1)[1]


def test_renderer_uses_google_material_icons():
    from src.services.ticket_image import ICON_DIR

    for name in ("local_parking", "directions_car", "two_wheeler", "calendar_today",
                 "schedule", "confirmation_number"):
        assert (ICON_DIR / f"{name}.png").is_file(), name
    source = (ROOT / "src/services/ticket_image.py").read_text(encoding="utf-8")
    assert 'icon("attach_money"' not in source


def test_renderer_uses_a_compact_high_resolution_canvas():
    from src.services.ticket_image import HEIGHT, SCALE, WIDTH

    assert (WIDTH, HEIGHT, SCALE) == (720, 1000, 3)


def test_qr_is_larger_inside_a_subtle_container():
    from PIL import Image
    from src.services.ticket_image import QR_BOX, SCALE, render_ticket

    assert QR_BOX[2] >= 300
    image = Image.open(io.BytesIO(render_ticket(BOOKING, None))).convert("RGBA")
    x, y = QR_BOX[0] * SCALE, QR_BOX[1] * SCALE
    assert image.getpixel((x - 18, y + 18))[3] == 255


def test_header_logo_and_confirmed_badge_are_larger():
    from PIL import Image
    from src.services.ticket_image import SCALE, render_ticket

    header = Image.open(io.BytesIO(render_ticket(BOOKING, None))).convert("RGB")
    header = header.crop((0, 0, header.width, 160 * SCALE))
    pixels = list(header.get_flattened_data())
    assert sum(1 for r, g, b in pixels if r > 170 and g < 90 and b < 100) > 8000
    assert sum(1 for r, g, b in pixels if g > 110 and r < 90 and b < 170) > 3400


def test_first_row_merges_floor_and_slot_without_showing_floor_value():
    source = (ROOT / "src/services/ticket_image.py").read_text(encoding="utf-8")
    render = source.split("def render_ticket", 1)[1]
    assert "FLOOR & SLOT" in render
    assert 'booking.get("slot_number")' in render
    assert "_floor(booking)" not in render


def test_first_row_values_are_equal_size_and_larger_than_vehicle_number():
    source = (ROOT / "src/services/ticket_image.py").read_text(encoding="utf-8")
    render = source.split("def render_ticket", 1)[1]
    assert '_amount(booking.get("estimated_amount")), 44' in render
    assert 'booking.get("slot_number"), 44' in render
    assert 'booking.get("vehicle_number"), 27' in render


def test_header_logo_and_badge_are_vertically_centered():
    from PIL import Image
    from src.services.ticket_image import SCALE, render_ticket

    header = Image.open(io.BytesIO(render_ticket(BOOKING, None))).convert("RGB")
    header = header.crop((0, 0, header.width, 140 * SCALE))
    pixels = header.load()

    def centre(matches):
        ys = [y for y in range(header.height) for x in range(header.width)
              if matches(*pixels[x, y])]
        assert ys
        return (min(ys) + max(ys)) / 2 / SCALE

    assert centre(lambda r, g, b: r > 170 and g < 90 and b < 100) == pytest.approx(90, abs=4)
    assert centre(lambda r, g, b: g > 110 and r < 90 and b < 170) == pytest.approx(90, abs=4)


def test_renderer_uses_inter_font():
    from src.services.ticket_image import FONT_PATH

    assert FONT_PATH.name == "Inter.ttf"
    assert FONT_PATH.is_file()


def test_sample_values_fit_without_ellipsis():
    from src.services.ticket_image import _fit_text

    cases = [
        ("F1-07", 44, 700, 320),
        ("B2-19", 44, 700, 320),
        ("₹ 999.00", 44, 700, 210),
        ("KA 90 A 5555", 27, 600, 360),
        ("28 Nov 2026", 22, 600, 180),
        ("09:00 AM", 22, 600, 180),
        ("₹ 50.00", 44, 700, 210),
        (BOOKING["booking_reference"], 16, 600, 640),
    ]
    for value, size, weight, max_width in cases:
        fitted, _font = _fit_text(value, size, weight, max_width, 0)
        assert "…" not in fitted, value


def test_complete_booking_reference_fits_below_qr():
    from src.services.ticket_image import _fit_text

    reference = "QSP-" + "X" * 80
    fitted, _font = _fit_text(reference, 16, 600, 640)
    assert fitted == reference


def test_browser_alt_text_uses_twelve_hour_time():
    js = (ROOT / "src/static/js/core/ticket.js").read_text(encoding="utf-8")
    assert "getHours() % 12 || 12" in js
    assert "' AM' : ' PM'" in js


def test_qr_helper_encodes_the_reference():
    from src.services.qr_code import qr_image

    image = qr_image(BOOKING["booking_reference"])
    assert image.size[0] == image.size[1]
    assert image.size[0] >= 400


def test_endpoint_streams_png_with_meaningful_filename(client, fake_transport, login):
    from tests.conftest import FakeResponse

    ref = BOOKING["booking_reference"]
    fake_transport.set("GET", f"api/bookings/{ref}", FakeResponse(BOOKING))
    login(client, role="CUSTOMER", user_id=2)

    response = client.get(f"/api/bookings/{ref}/ticket.png?download=1")
    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert f'QSPARK_Ticket_{ref}.png' in response.headers["Content-Disposition"]

    from PIL import Image
    assert Image.open(io.BytesIO(response.data)).format == "PNG"


def test_legacy_jpg_route_returns_the_same_png(client, fake_transport, login):
    from tests.conftest import FakeResponse

    ref = BOOKING["booking_reference"]
    fake_transport.set("GET", f"api/bookings/{ref}", FakeResponse(BOOKING))
    login(client, role="CUSTOMER", user_id=2)

    png = client.get(f"/api/bookings/{ref}/ticket.png")
    legacy = client.get(f"/api/bookings/{ref}/ticket.jpg")
    assert legacy.status_code == 200
    assert legacy.mimetype == "image/png"
    assert legacy.data == png.data


def test_endpoint_requires_authentication(client):
    response = client.get(f"/api/bookings/{BOOKING['booking_reference']}/ticket.png")
    assert response.status_code == 401


def test_endpoint_rejects_another_customers_booking(client, fake_transport, login):
    from tests.conftest import FakeResponse

    ref = BOOKING["booking_reference"]
    fake_transport.set("GET", f"api/bookings/{ref}",
                       FakeResponse(dict(BOOKING, user_id=99)))
    login(client, role="CUSTOMER", user_id=2)
    assert client.get(f"/api/bookings/{ref}/ticket.png").status_code == 403


def test_endpoint_renders_non_confirmed_status_without_qr(client, fake_transport, login):
    from tests.conftest import FakeResponse

    ref = BOOKING["booking_reference"]
    fake_transport.set("GET", f"api/bookings/{ref}",
                       FakeResponse(dict(BOOKING, booking_status="HELD")))
    login(client, role="CUSTOMER", user_id=2)
    response = client.get(f"/api/bookings/{ref}/ticket.png")
    assert response.status_code == 200
    assert response.mimetype == "image/png"


def test_templates_share_one_ticket_component():
    for name in ("booking.html", "confirm.html", "my_bookings.html"):
        html = (ROOT / "src/templates" / name).read_text(encoding="utf-8")
        assert "/ticket.png" in html, name
        assert "QSTicket.html(" not in html, name
        assert "QSTicket.download(" not in html, name
        assert 'class="ticket"' not in html, name
        assert "SCAN AT GATE" not in html, name


def test_landing_sample_uses_the_same_rendered_design():
    html = (ROOT / "src/templates/landing.html").read_text(encoding="utf-8")
    assert "ticket-sample.png" in html
    assert "QR-LandingPage.webp" not in html
    assert 'class="ticket"' not in html


pytest.importorskip("playwright.sync_api")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.browser_support import live_server, sign_in  # noqa: E402


@pytest.fixture(scope="module")
def base_url():
    with live_server(5094) as (url, fake):
        yield url, fake


def test_downloaded_png_qr_decodes_to_booking_reference(base_url):
    from src.services.ticket_image import QR_BOX, SCALE
    from tests.conftest import FakeResponse

    url, fake = base_url
    ref = "QSP-20261128-093012345678-ABCDEF12"
    fake.set("GET", f"api/bookings/{ref}", FakeResponse(dict(BOOKING, user_id=2)))
    with sync_playwright() as p:
        page = p.chromium.launch().new_page()
        sign_in(page, url, "cust1")
        page.add_script_tag(path=str(ROOT / "src/static/js/vendor/jsqr.min.js"))
        box = [int(v * SCALE) for v in QR_BOX]
        decoded = page.evaluate("""async ([url, box]) => {
          const blob = await (await fetch(url)).blob();
          const bitmap = await createImageBitmap(blob);
          const canvas = document.createElement('canvas');
          canvas.width = bitmap.width; canvas.height = bitmap.height;
          canvas.getContext('2d').drawImage(bitmap, 0, 0);
          const crop = canvas.getContext('2d').getImageData(box[0], box[1], box[2], box[3]);
          const code = jsQR(crop.data, crop.width, crop.height);
          return code ? code.data : null;
        }""", [f"{url}/api/bookings/{ref}/ticket.png", box])
        assert decoded == ref
        page.close()

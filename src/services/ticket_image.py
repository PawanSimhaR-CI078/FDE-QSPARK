"""Server-rendered QSPARK parking pass: one fixed-size JPG for screen and download."""

import io
import re
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from src.services.qr_code import qr_image

WIDTH, HEIGHT, SCALE = 720, 1080, 3
# Crop rectangle of the QR itself (logical pixels); also used by the decode test.
QR_BOX = (220, 690, 280, 280)

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
LOGO_PATH = STATIC_DIR / "images/logo-dark.webp"
FOOTER_LOGO_PATH = STATIC_DIR / "images/logo-light.webp"
ICON_DIR = STATIC_DIR / "icons"
FONT_PATH = STATIC_DIR / "fonts/Inter.ttf"

WHITE = (255, 255, 255)
NAVY = (15, 23, 42)
BLUE = (37, 99, 235)
BLUE_TINT = (239, 246, 255)
MUTED = (71, 85, 105)
LIGHT = (148, 163, 184)
BORDER = (226, 232, 240)
CANVAS = (238, 242, 247)
RED = (220, 38, 38)
GREEN, GREEN_BG = (5, 150, 105), (236, 253, 245)
AMBER, AMBER_BG = (217, 119, 6), (255, 251, 235)
SLATE, SLATE_BG = (100, 116, 139), (241, 245, 249)

STATUS = {
    "CONFIRMED": ("Confirmed", GREEN_BG, GREEN),
    "COMPLETED": ("Completed", BLUE_TINT, BLUE),
    "HELD": ("Held", AMBER_BG, AMBER),
    "CANCELLED": ("Cancelled", SLATE_BG, SLATE),
    "EXPIRED": ("Expired", SLATE_BG, SLATE),
}

_font_cache = {}
_logo_cache = {}
_icon_cache = {}


def _font(size, weight=400):
    key = (max(9, int(size)), int(weight))
    if key not in _font_cache:
        font = ImageFont.truetype(str(FONT_PATH), key[0] * SCALE)
        try:
            font.set_variation_by_axes([14, key[1]])
        except (AttributeError, OSError, ValueError):
            pass
        _font_cache[key] = font
    return _font_cache[key]


def _measure(font, value, tracking=0):
    return sum(font.getlength(ch) for ch in value) + tracking * SCALE * max(0, len(value) - 1)


def _fit_text(value, size, weight=400, max_width=None, tracking=0):
    value = "—" if value is None or value == "" else str(value)
    font = _font(size, weight)
    if max_width:
        limit = max_width * SCALE
        while size > 9 and _measure(font, value, tracking) > limit:
            size -= 1
            font = _font(size, weight)
        original = value
        while value and _measure(font, value + "…", tracking) > limit:
            value = value[:-1]
        if value != original:
            value += "…"
    return value, font


def _dt(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def _date(value):
    d = _dt(value)
    return d.strftime("%d %b %Y") if d else str(value or "—")


def _time(value):
    raw = str(value or "").strip()
    if not raw:
        return "—"
    d = _dt(raw)
    if d:
        return d.strftime("%I:%M %p")
    if re.fullmatch(r"\d{1,2}:\d{2}\s*(AM|PM)", raw, re.IGNORECASE):
        return raw.upper().replace("  ", " ")
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(raw, fmt).strftime("%I:%M %p")
        except ValueError:
            continue
    return "—"


def _amount(value):
    try:
        return f"₹ {float(value or 0):,.2f}"
    except (TypeError, ValueError):
        return "₹ 0.00"


def _status(booking):
    raw = str(booking.get("booking_status") or "").upper()
    return (raw.title(), SLATE_BG, SLATE) if raw not in STATUS else STATUS[raw]


def _floor(booking):
    return booking.get("floor_code") or str(booking.get("slot_number") or "").split("-")[0] or "—"


def ticket_alt_text(booking):
    """Text alternative carrying every value shown on the pass."""
    status = _status(booking)[0]
    return (
        f"QSPARK parking pass. Booking reference {booking.get('booking_reference') or 'unknown'}. "
        f"Status {status}. Slot {booking.get('slot_number') or 'unknown'} on floor {_floor(booking)}. "
        f"Vehicle {booking.get('vehicle_number') or 'unknown'}, {booking.get('vehicle_type') or 'unknown'}. "
        f"Date {_date(booking.get('booked_from'))}, entry {_time(booking.get('booked_from'))}, "
        f"exit {_time(booking.get('booked_until'))}. Amount {_amount(booking.get('estimated_amount'))}. "
        "Valid on booking date."
    )


def render_ticket(booking, qr_png=None):
    """Return deterministic JPEG bytes for a fixed 720x1080 logical pass."""
    img = Image.new("RGB", (WIDTH * SCALE, HEIGHT * SCALE), CANVAS)
    d = ImageDraw.Draw(img)

    def R(*values):
        return tuple(int(v * SCALE) for v in values)

    def text(x, y, value, size, fill, weight=500, max_width=None, tracking=0, center=False):
        value, font = _fit_text(value, size, weight, max_width, tracking)
        width_px = _measure(font, value, tracking)
        if center:
            x = (WIDTH - width_px / SCALE) / 2
        x_px = int(x * SCALE)
        if tracking:
            for ch in value:
                d.text((x_px, int(y * SCALE)), ch, font=font, fill=fill)
                x_px += int(font.getlength(ch) + tracking * SCALE)
        else:
            d.text((x_px, int(y * SCALE)), value, font=font, fill=fill)

    def centered_in_box(x1, y1, x2, y2, value, size, weight, fill, max_width=None):
        value, font = _fit_text(value, size, weight, max_width)
        box = font.getbbox(value)
        width = _measure(font, value) / SCALE
        height = (box[3] - box[1]) / SCALE
        x = (x1 + x2 - width) / 2
        y = (y1 + y2 - height) / 2 - box[1] / SCALE
        text(x, y, value, size, fill, weight=weight, max_width=max_width)

    def rounded(coords, radius, fill, outline=None, width=1):
        d.rounded_rectangle(R(*coords), radius=radius * SCALE, fill=fill,
                            outline=outline, width=width * SCALE)

    def hairline(y, x1=56, x2=664):
        d.line(R(x1, y, x2, y), fill=BORDER, width=SCALE)

    def paste_logo(path, x, y, height):
        key = (str(path), height)
        if key not in _logo_cache:
            source = Image.open(path).convert("RGBA")
            width = round(source.width * height / source.height)
            _logo_cache[key] = source.resize((width * SCALE, height * SCALE), Image.Resampling.LANCZOS)
        logo = _logo_cache[key]
        img.paste(logo, (int(x * SCALE), int(y * SCALE)), logo)

    def icon(name, colour, size, x, y):
        key = (name, colour, size)
        if key not in _icon_cache:
            source = Image.open(ICON_DIR / f"{name}.png").convert("RGBA")
            tinted = Image.new("RGBA", source.size, colour + (255,))
            tinted.putalpha(source.getchannel("A"))
            _icon_cache[key] = tinted.resize((size * SCALE, size * SCALE), Image.Resampling.LANCZOS)
        glyph = _icon_cache[key]
        img.paste(glyph, (int(x * SCALE), int(y * SCALE)), glyph)

    rounded((20, 20, 700, 1060), 24, WHITE, BORDER)
    rounded((20, 20, 700, 160), 24, NAVY)
    d.rectangle(R(20, 140, 700, 160), fill=NAVY)
    paste_logo(LOGO_PATH, 56, 44, 38)
    text(56, 104, "PARKING PASS", 11, (191, 201, 216), weight=500, tracking=2.4)
    d.rectangle(R(56, 146, 128, 149), fill=RED)

    label, pill_bg, pill_fg = _status(booking)
    pill_width = _measure(_font(14, 600), label) / SCALE + 30
    rounded((664 - pill_width, 50, 664, 82), 16, pill_bg)
    d.ellipse(R(664 - pill_width + 14, 62, 664 - pill_width + 22, 70), fill=pill_fg)
    centered_in_box(664 - pill_width + 24, 50, 656, 82, label, 14, 600, pill_fg)

    icon("local_parking", BLUE, 20, 56, 186)
    text(84, 188, "SLOT", 11, MUTED, weight=600, tracking=1.6)
    text(56, 214, booking.get("slot_number"), 56, NAVY, weight=700, max_width=340)
    d.line(R(424, 186, 424, 288), fill=BORDER, width=SCALE)
    text(456, 188, "FLOOR", 11, MUTED, weight=600, tracking=1.6)
    text(456, 214, _floor(booking), 42, NAVY, weight=600, max_width=180)
    hairline(306)

    vehicle_type = str(booking.get("vehicle_type") or "")
    two_wheeler = any(word in vehicle_type.lower() for word in ("bike", "motor", "scoot", "cycle"))
    icon("two_wheeler" if two_wheeler else "directions_car", NAVY, 22, 56, 332)
    text(88, 334, "VEHICLE NUMBER", 11, MUTED, weight=600, tracking=1.4)
    text(88, 356, booking.get("vehicle_number"), 27, NAVY, weight=600, max_width=350)
    rounded((520, 332, 664, 378), 22, BLUE_TINT)
    centered_in_box(520, 332, 664, 378, vehicle_type or "—", 17, 600, BLUE, max_width=124)
    hairline(400)

    for x, name, icon_name in ((56, "DATE", "calendar_today"),
                               (260, "ENTRY", "schedule"),
                               (464, "EXIT", "schedule")):
        icon(icon_name, BLUE, 18, x, 424)
        text(x + 26, 426, name, 11, MUTED, weight=600, tracking=1.4)
    text(56, 456, _date(booking.get("booked_from")), 22, NAVY, weight=600, max_width=180)
    text(260, 456, _time(booking.get("booked_from")), 22, NAVY, weight=600, max_width=180)
    text(464, 456, _time(booking.get("booked_until")), 22, NAVY, weight=600, max_width=180)
    d.line(R(248, 420, 248, 496), fill=BORDER, width=SCALE)
    d.line(R(452, 420, 452, 496), fill=BORDER, width=SCALE)
    hairline(514)

    text(56, 540, "PAID AMOUNT" if str(booking.get("booking_status") or "").upper()
         in ("CONFIRMED", "COMPLETED") else "ESTIMATED AMOUNT",
         11, MUTED, weight=600, tracking=1.4)
    text(56, 562, _amount(booking.get("estimated_amount")), 40, NAVY, weight=700, max_width=440)
    icon("attach_money", BLUE, 26, 626, 566)
    hairline(632)

    ref_label = "BOOKING REFERENCE"
    label_width = _measure(_font(11, 600), ref_label, 1.6) / SCALE
    row_x = (WIDTH - 18 - 8 - label_width) / 2
    icon("confirmation_number", MUTED, 18, row_x, 654)
    text(row_x + 26, 656, ref_label, 11, MUTED, weight=600, tracking=1.6)

    if str(booking.get("booking_status") or "").upper() == "CONFIRMED":
        ref = str(booking.get("booking_reference") or "—")
        source = Image.open(io.BytesIO(qr_png)).convert("RGB") if qr_png else qr_image(ref)
        qr = source.resize(R(QR_BOX[2], QR_BOX[3]), Image.Resampling.NEAREST)
        img.paste(qr, R(QR_BOX[0], QR_BOX[1]))
    else:
        text(360, 830, "QR available after payment", 17, MUTED, center=True)

    text(360, 990, booking.get("booking_reference"), 16, NAVY, weight=600,
         max_width=640, center=True)

    hairline(1020)
    paste_logo(FOOTER_LOGO_PATH, 56, 1030, 16)
    validity = "Valid on booking date only"
    validity_width = _measure(_font(11), validity) / SCALE
    text(664 - validity_width, 1032, validity, 11, MUTED, weight=400)

    out = io.BytesIO()
    img.save(out, format="JPEG", quality=95, subsampling=0, optimize=False)
    return out.getvalue()

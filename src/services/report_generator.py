"""Server-side Revenue Collection Report generation (DOCX and PDF).

All financial figures come from ORDS responses. The generator never calls the
Flask app over HTTP and never computes money on the client. Both formats are
rendered from the single dict returned by ``build_revenue_report_data``.
"""

from collections import Counter
from datetime import date, datetime
from io import BytesIO
from pathlib import Path

from docxtpl import DocxTemplate, InlineImage
from docx.shared import Inches
from jinja2 import Environment
from PIL import Image, ImageDraw, ImageFont

from src.services.ords import ords_get
from src.services.pdf_report import ReportRenderError, render_pdf

_ROOT = Path(__file__).resolve().parents[2]
_TEMPLATE = _ROOT / "src" / "templates" / "revenue_report_template.docx"
_LOGO = _ROOT / "src" / "static" / "images" / "logo-dark.webp"
_WAVE = _ROOT / "src" / "static" / "images" / "Login.webp"
_REPORT_PATHS = (
    "api/admin/reports/revenue",
    "api/admin/reports/revenue-summary",
    "api/super-admin/analytics/overview",
    "api/super-admin/analytics/revenue",
)
_FETCHED_STATUSES = ("COMPLETED", "CANCELLED", "HELD", "CONFIRMED")


class ReportDataError(Exception):
    """Raised when ORDS data cannot produce a trustworthy report."""


def parse_report_dates(date_from=None, date_to=None):
    """Return a validated ISO date pair, defaulting to the current month."""
    today = date.today()

    def parse(value, label, default):
        if value in (None, ""):
            return default
        try:
            return datetime.strptime(value, "%Y-%m-%d").date()
        except (TypeError, ValueError):
            raise ValueError(f"{label} must be a valid YYYY-MM-DD date")

    start = parse(date_from, "date_from", today.replace(day=1))
    end = parse(date_to, "date_to", today)
    if start > end:
        raise ValueError("date_from must not be later than date_to")
    return start.isoformat(), end.isoformat()


def _number(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _money(value):
    return f"₹{_number(value):,.2f}"


def _fetch(client, path, params, actor_user_id, actor_role):
    status, body = client(path, params=dict(params), actor_user_id=actor_user_id,
                          actor_role=actor_role)
    if status != 200 or not isinstance(body, dict):
        raise ReportDataError(f"Unable to load {path}")
    if body.get("code") not in (None, 200):
        raise ReportDataError(f"ORDS returned an error for {path}")
    return {key: value for key, value in body.items() if key != "code"}


def _png(image):
    stream = BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()


def _chart_font():
    return ImageFont.load_default(size=34)


def _day_label(value, count):
    text = str(value or "")
    return text[-2:] if count > 14 else text[-5:]


def _show_amount_labels(count):
    return count <= 14


def _daily_chart_png(by_day):
    width, height = 1600, 620
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font = _chart_font()
    baseline = 500
    for step in range(5):
        y = baseline - step * 100
        draw.line((70, y, width - 40, y), fill=(226, 232, 240), width=1)
    draw.line((70, baseline, width - 40, baseline), fill=(100, 116, 139), width=2)
    if not by_day:
        draw.text((90, 210), "No daily collection data for the selected period",
                  fill=(71, 85, 105), font=font)
    else:
        amounts = [_number(row.get("amount")) for row in by_day]
        ceiling = max(amounts) or 1
        slot = (width - 130) / len(by_day)
        bar_width = max(16, min(96, slot * 0.55))
        show_amounts = _show_amount_labels(len(by_day))
        for index, (row, amount) in enumerate(zip(by_day, amounts)):
            x = 85 + index * slot
            top = baseline - 400 * amount / ceiling
            draw.rectangle((x, top, x + bar_width, baseline), fill=(37, 99, 235))
            if show_amounts:
                draw.text((x, max(8, top - 40)), f"{amount:,.2f}",
                          fill=(15, 23, 42), font=font)
            draw.text((x, baseline + 14), _day_label(row.get("day"), len(by_day)),
                      fill=(71, 85, 105), font=font)
    return _png(image)


def _logo_png():
    with Image.open(_LOGO) as source:
        return _png(source.convert("RGBA"))


def _wave_png():
    # shortcut: the supplied 6001x4000 banner is cropped to its red/navy wave band
    # (y=2800..3300), then downscaled; upgrade if the source artwork changes.
    with Image.open(_WAVE) as source:
        width, height = source.size
        wave = source.crop((0, int(height * 0.70), width, int(height * 0.825)))
        target_width = 1800
        target_height = round(target_width * wave.height / wave.width)
        wave = wave.resize((target_width, target_height), Image.Resampling.LANCZOS)
        return _png(wave.convert("RGB"))


def _rows_with_fallback(rows, fallback):
    return rows or [fallback]


def build_revenue_report_data(date_from=None, date_to=None, *, actor_user_id=None,
                              actor_role=None, generated_by="", client=None):
    """Fetch ORDS once and return every value both report formats render."""
    start, end = parse_report_dates(date_from, date_to)
    client = client or ords_get
    params = {"date_from": start, "date_to": end}

    revenue = _fetch(client, _REPORT_PATHS[0], params, actor_user_id, actor_role)
    summary = _fetch(client, _REPORT_PATHS[1], params, actor_user_id, actor_role)
    _fetch(client, _REPORT_PATHS[2], params, actor_user_id, actor_role)
    analytics = _fetch(client, _REPORT_PATHS[3], params, actor_user_id, actor_role)

    all_bookings = _fetch(client, "api/admin/bookings", params, actor_user_id, actor_role)
    status_counts = {}
    for status in _FETCHED_STATUSES:
        payload = _fetch(client, "api/admin/bookings", {**params, "status": status},
                         actor_user_id, actor_role)
        status_counts[status] = int(payload.get("total") or 0)

    floors = revenue.get("floor_revenue") or []
    summary_rows = summary.get("revenue_summary") or []
    by_day = analytics.get("by_day") or []
    by_vehicle = analytics.get("by_vehicle_type") or []
    booking_items = all_bookings.get("items") or []

    gross = sum(_number(row.get("total_amount")) for row in summary_rows
                if row.get("collection_type") in ("BOOKING_CHARGE", "OVERTIME_CHARGE"))
    refunds = sum(_number(row.get("total_amount")) for row in summary_rows
                  if row.get("collection_type") == "REFUND_REVERSAL")
    if not summary_rows:
        gross = sum(_number(row.get("total_revenue")) for row in floors)
    net = sum(_number(row.get("net_revenue")) for row in floors) or (gross - refunds)
    total_bookings = all_bookings.get("total") or len(booking_items)
    completed = status_counts["COMPLETED"]
    average = net / completed if completed else None
    pending = status_counts["HELD"] + status_counts["CONFIRMED"]
    other = max(0, int(total_bookings) - sum(status_counts.values()))

    vehicle_bookings = Counter(row.get("vehicle_type") or "Unknown" for row in booking_items)
    top_floor = max(floors, key=lambda row: _number(row.get("net_revenue")), default=None)
    top_day = max(by_day, key=lambda row: _number(row.get("amount")), default=None)
    top_vehicle = max(vehicle_bookings.items(), key=lambda pair: pair[1], default=None)
    contribution = ""
    share = None
    if top_floor and net:
        share = 100 * _number(top_floor.get("net_revenue")) / net
        contribution = f"{top_floor.get('floor_code')} contributes {share:.1f}% of net floor revenue."
    else:
        contribution = "Floor contribution is unavailable for this period."

    collection_rows = _rows_with_fallback(
        [{"type": row.get("collection_type") or "Unknown",
          "count": row.get("count") or 0,
          "amount": _money(row.get("total_amount"))} for row in summary_rows],
        {"type": "No collection data for the selected period", "count": "-", "amount": "-"},
    )
    floor_rows = _rows_with_fallback(
        [{"floor": row.get("floor_code") or "Unknown",
          "bookings": row.get("booking_count") or 0,
          "gross": _money(row.get("total_revenue")),
          "net": _money(row.get("net_revenue"))} for row in floors],
        {"floor": "No floor revenue for the selected period", "bookings": "-",
         "gross": "-", "net": "-"},
    )
    vehicle_rows = _rows_with_fallback(
        [{"type": row.get("type_name") or "Unknown",
          "collected_amount": _money(row.get("amount")),
          "bookings": vehicle_bookings.get(row.get("type_name"), 0)}
         for row in by_vehicle] or
        [{"type": name, "collected_amount": "₹0.00", "bookings": count}
         for name, count in vehicle_bookings.items()],
        {"type": "No vehicle activity for the selected period",
         "collected_amount": "-", "bookings": "-"},
    )

    observations = []
    if gross:
        observations.append(
            f"Net revenue is {100 * net / gross:.1f}% of gross collections after refund reversals."
        )
        observations.append(f"Refund reversals represent {100 * refunds / gross:.1f}% of gross collections.")
    if not (gross or refunds or booking_items):
        observations.append("No collection or booking activity was recorded for the selected period.")
    else:
        observations.append("Totals are taken from ORDS responses using the same date filter throughout.")

    def insight(label, value):
        return {"label": label, "value": value or "N/A"}

    insights = [
        insight("Highest collection day",
                f"{top_day.get('day')} · {_money(top_day.get('amount'))}" if top_day else "N/A"),
        insight("Highest net revenue floor",
                f"{top_floor.get('floor_code')} · {_money(top_floor.get('net_revenue'))}"
                if top_floor else "N/A"),
        insight("Most-used vehicle type",
                f"{top_vehicle[0]} · {top_vehicle[1]} bookings" if top_vehicle else "N/A"),
        insight("Highest floor contribution",
                f"{top_floor.get('floor_code')} · {share:.1f}%" if share is not None else "N/A"),
    ]

    return {
        "date_from": start,
        "date_to": end,
        "report_period": f"Collection period: {start} to {end}",
        "basis_note": (
            "Collection and summary rows use the collection date; floor, vehicle "
            "and daily analytics use the booking start date."
        ),
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "generated_by": generated_by or "QSPARK",
        "gross_revenue": _money(gross),
        "total_refunds": _money(refunds),
        "net_revenue": _money(net),
        "avg_revenue_per_booking": _money(average) if average is not None else "N/A",
        "completed_bookings": completed,
        "cancelled_bookings": status_counts["CANCELLED"],
        "pending_bookings": pending,
        "other_bookings": other,
        "total_bookings": total_bookings,
        "executive_summary": (
            f"Between {start} and {end}, QSPARK recorded {_money(gross)} in gross collections, "
            f"{_money(refunds)} in refund reversals and {_money(net)} in net revenue across "
            f"{total_bookings} bookings."
        ),
        "reconciliation": f"{_money(gross)} - {_money(refunds)} = {_money(net)}",
        "collection_rows": collection_rows,
        "floor_rows": floor_rows,
        "vehicle_rows": vehicle_rows,
        "insights": insights,
        "observations": observations,
        "daily_points": by_day,
        "daily_chart_png": _daily_chart_png(by_day),
        "logo_png": _logo_png(),
        "wave_png": _wave_png(),
        "column_labels": {
            "floor_bookings": "Bookings with collections",
            "vehicle_amount": "Collected amount",
        },
        "highest_day": (
            f"Highest collection day: {top_day.get('day')} ({_money(top_day.get('amount'))})."
            if top_day else "Highest collection day: N/A."
        ),
        "highest_floor": (
            f"Highest net floor: {top_floor.get('floor_code')} "
            f"({_money(top_floor.get('net_revenue'))})."
            if top_floor else "Highest net floor: N/A."
        ),
        "most_used_vehicle": (
            f"Most used vehicle type: {top_vehicle[0]} ({top_vehicle[1]} bookings)."
            if top_vehicle else "Most used vehicle type: N/A."
        ),
        "contribution_text": contribution,
    }


def generate_revenue_report(date_from=None, date_to=None, *, actor_user_id=None,
                            actor_role=None, generated_by="", client=None):
    """Build the DOCX report from the shared data object."""
    data = build_revenue_report_data(
        date_from, date_to, actor_user_id=actor_user_id, actor_role=actor_role,
        generated_by=generated_by, client=client,
    )
    template = DocxTemplate(_TEMPLATE)
    context = dict(data)
    context["daily_chart"] = InlineImage(
        template, BytesIO(data["daily_chart_png"]), width=Inches(6.6))
    context["header_logo"] = InlineImage(
        template, BytesIO(data["logo_png"]), width=Inches(1.35))
    context["header_wave"] = InlineImage(
        template, BytesIO(data["wave_png"]), width=Inches(7.1))
    context["observations"] = " ".join(data["observations"])
    template.render(context, jinja_env=Environment(autoescape=True))
    stream = BytesIO()
    template.save(stream)
    filename = f"QSPARK_Revenue_Report_{data['date_from']}_to_{data['date_to']}.docx"
    return stream.getvalue(), filename


def generate_revenue_pdf(date_from=None, date_to=None, *, actor_user_id=None,
                         actor_role=None, generated_by="", client=None):
    """Build the PDF report from the same data object as the DOCX."""
    data = build_revenue_report_data(
        date_from, date_to, actor_user_id=actor_user_id, actor_role=actor_role,
        generated_by=generated_by, client=client,
    )
    filename = f"QSPARK_Revenue_Report_{data['date_from']}_to_{data['date_to']}.pdf"
    return render_pdf(data), filename

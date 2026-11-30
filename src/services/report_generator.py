"""Server-side Revenue Collection Report generation (DOCX).

All financial figures come from ORDS responses. The generator never calls the
Flask app over HTTP and never computes money on the client.
"""

from collections import Counter
from datetime import date, datetime
from io import BytesIO
from pathlib import Path

from docxtpl import DocxTemplate, InlineImage
from docx.shared import Inches
from jinja2 import Environment
from PIL import Image, ImageDraw

from src.services.ords import ords_get

_TEMPLATE = Path(__file__).resolve().parents[2] / "src" / "templates" / "revenue_report_template.docx"
_REPORT_PATHS = (
    "api/admin/reports/revenue",
    "api/admin/reports/revenue-summary",
    "api/super-admin/analytics/overview",
    "api/super-admin/analytics/revenue",
)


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


def _daily_chart(document, by_day):
    width, height = 1200, 360
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    draw.line((60, 300, width - 30, 300), fill=(90, 90, 90), width=2)
    if not by_day:
        draw.text((70, 140), "No daily collection data for the selected period",
                  fill=(80, 80, 80))
    else:
        amounts = [_number(row.get("amount")) for row in by_day]
        ceiling = max(amounts) or 1
        slot = (width - 100) / len(by_day)
        bar_width = max(14, min(80, slot * 0.6))
        for index, (row, amount) in enumerate(zip(by_day, amounts)):
            x = 70 + index * slot
            top = 300 - 220 * amount / ceiling
            draw.rectangle((x, top, x + bar_width, 300), fill=(23, 105, 170))
            draw.text((x, top - 18), _money(amount), fill=(30, 30, 30))
            label = str(row.get("day") or "")[-5:]
            draw.text((x, 310), label, fill=(70, 70, 70))
    stream = BytesIO()
    image.save(stream, format="PNG")
    stream.seek(0)
    return InlineImage(document, stream, width=Inches(6.2))


def _rows_with_fallback(rows, fallback):
    return rows or [fallback]


def generate_revenue_report(date_from=None, date_to=None, *, actor_user_id=None,
                            actor_role=None, generated_by="", client=None):
    """Build a three-page DOCX report and return ``(bytes, filename)``."""
    start, end = parse_report_dates(date_from, date_to)
    client = client or ords_get
    params = {"date_from": start, "date_to": end}

    revenue = _fetch(client, _REPORT_PATHS[0], params, actor_user_id, actor_role)
    summary = _fetch(client, _REPORT_PATHS[1], params, actor_user_id, actor_role)
    _fetch(client, _REPORT_PATHS[2], params, actor_user_id, actor_role)
    analytics = _fetch(client, _REPORT_PATHS[3], params, actor_user_id, actor_role)

    all_bookings = _fetch(client, "api/admin/bookings", params, actor_user_id, actor_role)
    status_counts = {}
    for status in ("COMPLETED", "CANCELLED", "HELD", "CONFIRMED"):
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
    completed = status_counts["COMPLETED"]
    average = net / completed if completed else None
    pending = status_counts["HELD"] + status_counts["CONFIRMED"]

    vehicle_bookings = Counter(row.get("vehicle_type") or "Unknown" for row in booking_items)
    top_floor = max(floors, key=lambda row: _number(row.get("net_revenue")), default=None)
    top_day = max(by_day, key=lambda row: _number(row.get("amount")), default=None)
    top_vehicle = max(vehicle_bookings.items(), key=lambda pair: pair[1], default=None)
    contribution = ""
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
          "collections": _money(row.get("amount")),
          "gross": _money(row.get("amount")),
          "bookings": vehicle_bookings.get(row.get("type_name"), 0)}
         for row in by_vehicle] or
        [{"type": name, "collections": "₹0.00", "gross": "₹0.00", "bookings": count}
         for name, count in vehicle_bookings.items()],
        {"type": "No vehicle activity for the selected period", "collections": "-",
         "gross": "-", "bookings": "-"},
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

    template = DocxTemplate(_TEMPLATE)
    context = {
        "report_period": f"Collection period: {start} to {end}",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "generated_by": generated_by or "QSPARK",
        "gross_revenue": _money(gross),
        "total_refunds": _money(refunds),
        "net_revenue": _money(net),
        "avg_revenue_per_booking": _money(average) if average is not None else "N/A",
        "executive_summary": (
            f"Between {start} and {end}, QSPARK recorded {_money(gross)} in gross collections, "
            f"{_money(refunds)} in refund reversals and {_money(net)} in net revenue across "
            f"{all_bookings.get('total') or len(booking_items)} bookings."
        ),
        "total_bookings": all_bookings.get("total") or len(booking_items),
        "completed_bookings": completed,
        "cancelled_bookings": status_counts["CANCELLED"],
        "pending_bookings": pending,
        "collection_rows": collection_rows,
        "floor_rows": floor_rows,
        "vehicle_rows": vehicle_rows,
        "daily_chart": _daily_chart(template, by_day),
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
        "observations": " ".join(observations),
    }
    template.render(context, jinja_env=Environment(autoescape=True))
    stream = BytesIO()
    template.save(stream)
    filename = f"QSPARK_Revenue_Report_{start}_to_{end}.docx"
    return stream.getvalue(), filename

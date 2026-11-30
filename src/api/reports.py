"""Report endpoints — all proxied to ORDS (JSON + CSV built from ORDS JSON)."""

import csv
import io

from flask import Blueprint, current_app, jsonify, make_response, request, send_file

from src.core.security import get_current_user, require_admin, require_role
from src.services.ords import actor_from_session, ords_get, ords_response
from src.services.report_generator import (
    ReportDataError, generate_revenue_pdf, generate_revenue_report,
    parse_report_dates,
)
from src.services.pdf_report import ReportRenderError

reports_bp = Blueprint("reports", __name__, url_prefix="/api/admin/reports")


@reports_bp.get("/occupancy")
@require_admin
def occupancy():
    actor_user_id, actor_role = actor_from_session()
    params = request.args.to_dict()
    status_code, body = ords_get("api/admin/reports/occupancy", params=params,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@reports_bp.get("/revenue")
@require_admin
def revenue():
    actor_user_id, actor_role = actor_from_session()
    params = request.args.to_dict()
    status_code, body = ords_get("api/admin/reports/revenue", params=params,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@reports_bp.get("/revenue-summary")
@require_role("SUPER_ADMIN")
def revenue_summary():
    actor_user_id, actor_role = actor_from_session()
    params = request.args.to_dict()
    status_code, body = ords_get("api/admin/reports/revenue-summary", params=params,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@reports_bp.get("/revenue-download")
@require_role("SUPER_ADMIN")
def revenue_download():
    """Generate the predefined Revenue Collection Report as a DOCX download."""
    try:
        date_from, date_to = parse_report_dates(
            request.args.get("date_from"), request.args.get("date_to"))
    except ValueError as exc:
        return jsonify({"error": str(exc), "code": 400}), 400

    actor_user_id, actor_role = actor_from_session()
    user = get_current_user() or {}
    try:
        payload, filename = generate_revenue_report(
            date_from, date_to, actor_user_id=actor_user_id, actor_role=actor_role,
            generated_by=user.get("full_name") or user.get("username") or "QSPARK",
        )
    except ReportDataError as exc:
        return jsonify({"error": str(exc), "code": 502}), 502

    return send_file(
        io.BytesIO(payload),
        mimetype=("application/vnd.openxmlformats-officedocument"
                  ".wordprocessingml.document"),
        as_attachment=True,
        download_name=filename,
    )


@reports_bp.get("/revenue-download.pdf")
@require_role("SUPER_ADMIN")
def revenue_download_pdf():
    """Generate the same Revenue Collection Report as a PDF download."""
    try:
        date_from, date_to = parse_report_dates(
            request.args.get("date_from"), request.args.get("date_to"))
    except ValueError as exc:
        return jsonify({"error": str(exc), "code": 400}), 400

    actor_user_id, actor_role = actor_from_session()
    user = get_current_user() or {}
    try:
        payload, filename = generate_revenue_pdf(
            date_from, date_to, actor_user_id=actor_user_id, actor_role=actor_role,
            generated_by=user.get("full_name") or user.get("username") or "QSPARK",
        )
    except (ReportDataError, ReportRenderError) as exc:
        return jsonify({"error": str(exc), "code": 502}), 502

    return send_file(
        io.BytesIO(payload),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )


@reports_bp.get("/occupancy-csv")
@require_role("SUPER_ADMIN")
def occupancy_csv():
    """Download occupancy report as CSV (built from ORDS)."""
    actor_user_id, actor_role = actor_from_session()
    params = request.args.to_dict()
    status_code, body = ords_get("api/admin/reports/occupancy", params=params,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    if status_code != 200 or not isinstance(body, dict):
        return ords_response((status_code, body))
    rows = body.get("floor_heatmaps", []) or []
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    si = io.StringIO()
    writer = csv.writer(si)
    writer.writerow(["floor_code", "floor_status", "total_slots", "occupied_slots", "occupancy_percent"])
    for r in rows:
        writer.writerow([r.get("floor_code"), r.get("floor_status"), r.get("total_slots"),
                         r.get("occupied_slots"), r.get("occupancy_percent")])
    response = make_response(si.getvalue())
    response.mimetype = "text/csv"
    response.headers["Content-Disposition"] = (
        f'attachment; filename="occupancy_report_{date_from}_{date_to}.csv"')
    return response


@reports_bp.get("/revenue-csv")
@require_role("SUPER_ADMIN")
def revenue_csv():
    """Download revenue report as CSV (built from ORDS)."""
    actor_user_id, actor_role = actor_from_session()
    params = request.args.to_dict()
    status_code, body = ords_get("api/admin/reports/revenue", params=params,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    if status_code != 200 or not isinstance(body, dict):
        return ords_response((status_code, body))
    rows = body.get("floor_revenue", []) or []
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    si = io.StringIO()
    writer = csv.writer(si)
    writer.writerow(["floor_code", "booking_count", "total_revenue", "net_revenue"])
    for r in rows:
        writer.writerow([r.get("floor_code"), r.get("booking_count"),
                         r.get("total_revenue"), r.get("net_revenue")])
    response = make_response(si.getvalue())
    response.mimetype = "text/csv"
    response.headers["Content-Disposition"] = (
        f'attachment; filename="revenue_report_{date_from}_{date_to}.csv"')
    return response
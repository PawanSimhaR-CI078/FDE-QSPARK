"""Report endpoints — JSON proxied to ORDS, CSV stays in Flask."""

import csv
import io
from flask import Blueprint, jsonify, request, make_response, current_app
from src.core.security import require_admin, require_role
from src.services.db import get_connection
from src.services.ords import ords_get, ords_response, actor_from_session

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


# ---------------------------------------------------------------------------
# CSV exports — stay in Flask (ORDS cannot stream CSV)
# ---------------------------------------------------------------------------

@reports_bp.get("/occupancy-csv")
@require_role("SUPER_ADMIN")
def occupancy_csv():
    """Download occupancy report as CSV."""
    from src.api.slots import _LIVE_STATUS_SQL

    conn = get_connection(current_app.config["DATABASE_PATH"])
    try:
        date_from = request.args.get("date_from")
        date_to = request.args.get("date_to")

        sql = f"""
            SELECT f.floor_code,
                   COUNT(s.slot_id) AS total_slots,
                   SUM(CASE WHEN {_LIVE_STATUS_SQL} IN ('RESERVED','OCCUPIED') THEN 1 ELSE 0 END) AS occupied_slots,
                   ROUND(100.0 * SUM(CASE WHEN {_LIVE_STATUS_SQL} IN ('RESERVED','OCCUPIED') THEN 1 ELSE 0 END) / COUNT(s.slot_id), 2) AS occupancy_percent
            FROM floors f
            LEFT JOIN parking_slots s ON s.floor_id = f.floor_id
            WHERE 1=1
        """
        params = []
        if date_from:
            sql += " AND EXISTS (SELECT 1 FROM bookings b WHERE b.slot_id = s.slot_id AND DATE(b.booked_from) >= ?)"
            params.append(date_from)
        if date_to:
            sql += " AND EXISTS (SELECT 1 FROM bookings b WHERE b.slot_id = s.slot_id AND DATE(b.booked_from) <= ?)"
            params.append(date_to)
        sql += " GROUP BY f.floor_id ORDER BY f.floor_code"

        rows = conn.execute(sql, params).fetchall()

        si = io.StringIO()
        writer = csv.writer(si)
        writer.writerow(["floor_code", "total_slots", "occupied_slots", "occupancy_percent"])
        for r in rows:
            writer.writerow([r["floor_code"], r["total_slots"], r["occupied_slots"], r["occupancy_percent"]])

        output = si.getvalue()
        response = make_response(output)
        response.mimetype = "text/csv"
        response.headers[
            "Content-Disposition"
        ] = f'attachment; filename="occupancy_report_{date_from}_{date_to}.csv"'
        return response
    finally:
        conn.close()


@reports_bp.get("/revenue-csv")
@require_role("SUPER_ADMIN")
def revenue_csv():
    """Download revenue report as CSV."""
    conn = get_connection(current_app.config["DATABASE_PATH"])
    try:
        date_from = request.args.get("date_from")
        date_to = request.args.get("date_to")

        sql = """
            SELECT f.floor_code,
                   rc.collection_type,
                   COUNT(rc.collection_id) AS count,
                   SUM(rc.amount) AS total_amount
            FROM revenue_collections rc
            JOIN bookings b ON rc.booking_id = b.booking_id
            JOIN parking_slots s ON s.slot_id = b.slot_id
            JOIN floors f ON f.floor_id = s.floor_id
            WHERE 1=1
        """
        params = []
        if date_from:
            sql += " AND DATE(rc.created_at) >= ?"
            params.append(date_from)
        if date_to:
            sql += " AND DATE(rc.created_at) <= ?"
            params.append(date_to)
        sql += " GROUP BY f.floor_code, rc.collection_type ORDER BY f.floor_code, rc.collection_type"

        rows = conn.execute(sql, params).fetchall()

        si = io.StringIO()
        writer = csv.writer(si)
        writer.writerow(["floor_code", "collection_type", "count", "total_amount"])
        for r in rows:
            writer.writerow([r["floor_code"], r["collection_type"], r["count"], r["total_amount"]])

        output = si.getvalue()
        response = make_response(output)
        response.mimetype = "text/csv"
        response.headers[
            "Content-Disposition"
        ] = f'attachment; filename="revenue_report_{date_from}_{date_to}.csv"'
        return response
    finally:
        conn.close()

"""QR code generation and admin scan entry/exit endpoints.

`generate` stays in Flask (PNG cannot be produced by ORDS).
`scan` is proxied to ORDS `api/qr/scan` (and the admin alias `api/admin/qr/scan`).
"""

import qrcode
import io
import base64
import logging
from flask import Blueprint, request, jsonify, session, current_app
from src.services.ords import ords_post, ords_response, actor_from_session

qr_bp = Blueprint("qr", __name__, url_prefix="/api/qr")
logger = logging.getLogger(__name__)


@qr_bp.post("/generate")
def generate():
    current_app.logger.info("QR generate requested ref=%r user=%s", request.get_json(silent=True), session.get('user_id'))
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Authentication required", "code": 401}), 401
    data = request.get_json(silent=True) or {}
    ref = data.get("booking_reference")
    if not ref:
        return jsonify({"error": "booking_reference required", "code": 400}), 400

    from src.services.db import get_connection
    conn = get_connection(current_app.config["DATABASE_PATH"])
    try:
        b = conn.execute(
            "SELECT * FROM bookings WHERE booking_reference = ?", (ref,)
        ).fetchone()
        if b is None:
            return jsonify({"error": "Booking not found", "code": 404}), 404
        if b["user_id"] != user_id and session.get("role") not in ("ADMIN", "SUPER_ADMIN"):
            return jsonify({"error": "Not authorized", "code": 403}), 403
        if b["booking_status"] != "CONFIRMED":
            return jsonify({"error": "Booking not confirmed", "code": 409}), 409

        img = qrcode.make(ref)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        qr_b64 = base64.b64encode(buf.read()).decode("utf-8")
        current_app.logger.info("QR generated ref=%s", ref)
        return jsonify({"booking_reference": ref, "qr_base64": qr_b64, "qr_data": ref})
    finally:
        conn.close()


@qr_bp.post("/scan")
def scan():
    """First scan -> ENTRY, second scan -> EXIT (upon overtime settlement)."""
    actor_user_id, actor_role = actor_from_session()
    if actor_user_id is None:
        return jsonify({"error": "Authentication required", "code": 401}), 401
    data = request.get_json(silent=True) or {}
    status_code, body = ords_post("api/qr/scan", json=data,
                                  actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))

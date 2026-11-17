"""QR code generation (PNG, stays in Flask) and admin scan (proxied to ORDS)."""

import base64
import io
import logging

import qrcode
from flask import Blueprint, current_app, jsonify, request, session

from src.services.ords import actor_from_session, ords_get, ords_post, ords_response

qr_bp = Blueprint("qr", __name__, url_prefix="/api/qr")
logger = logging.getLogger(__name__)


@qr_bp.post("/generate")
def generate():
    current_app.logger.info("QR generate requested ref=%r user=%s",
                            request.get_json(silent=True), session.get("user_id"))
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Authentication required", "code": 401}), 401
    data = request.get_json(silent=True) or {}
    ref = data.get("booking_reference")
    if not ref:
        return jsonify({"error": "booking_reference required", "code": 400}), 400

    _, role = actor_from_session()
    status_code, body = ords_get(f"api/bookings/{ref}",
                                 actor_user_id=user_id, actor_role=role)
    if status_code == 0 or not isinstance(body, dict):
        return jsonify({"error": "Booking not found", "code": 502}), 502
    if body.get("error"):
        code = int(body.get("code") or 404)
        if code not in (403, 404, 409):
            code = 404
        return jsonify({"error": body["error"], "code": code}), code

    owner = body.get("user_id")
    if owner != user_id and role not in ("ADMIN", "SUPER_ADMIN"):
        return jsonify({"error": "Not authorized", "code": 403}), 403
    if body.get("booking_status") != "CONFIRMED":
        return jsonify({"error": "Booking not confirmed", "code": 409}), 409

    img = qrcode.make(ref)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    qr_b64 = base64.b64encode(buf.read()).decode("utf-8")
    current_app.logger.info("QR generated ref=%s", ref)
    return jsonify({"booking_reference": ref, "qr_base64": qr_b64, "qr_data": ref})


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
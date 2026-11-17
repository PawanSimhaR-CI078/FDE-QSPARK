"""Slot availability endpoints — all proxied to ORDS.

`control_status` is the stored state (ACTIVE / ADMIN_RESERVED / MAINTENANCE / INACTIVE).
The live `status` (AVAILABLE / RESERVED / OCCUPIED / MAINTENANCE / INACTIVE) is computed
by the ORDS `QSPARK_V_SLOTS_LIVE` view.

"""

from flask import Blueprint, jsonify, request, current_app
from src.services.ords import ords_get, ords_response

slots_bp = Blueprint("slots", __name__, url_prefix="/api/slots")

_COLORS = {
    "AVAILABLE": "green", "RESERVED": "amber", "OCCUPIED": "red",
    "MAINTENANCE": "grey", "INACTIVE": "grey",
}


@slots_bp.get("/floors")
def floors():
    """Floors with live capacity counts (used by the booking wizard)."""
    status, body = ords_get("api/slots/floors")
    return ords_response((status, body))


@slots_bp.get("/vehicle-types")
def vehicle_types():
    status, body = ords_get("api/slots/vehicle-types")
    return ords_response((status, body))


@slots_bp.get("/availability")
def availability():
    """Slots with live status.

    Query params: floor_id, vehicle_type_id (both optional).
    Proxies to ORDS, then adds color mapping and total so the response
    shape stays identical to the previous SQLite version.
    """
    floor_id = request.args.get("floor_id", type=int)
    vehicle_type_id = request.args.get("vehicle_type_id", type=int)

    params = {}
    if floor_id is not None:
        params["floor_id"] = floor_id
    if vehicle_type_id is not None:
        params["vehicle_type_id"] = vehicle_type_id

    status, body = ords_get("api/slots/availability", params=params)
    if status != 200:
        return ords_response((status, body))

    # The ORDS handler writes a bare JSON array; accept {"items": [...]} too.
    if isinstance(body, dict) and "code" in body:
        return ords_response((status, body))
    items = body if isinstance(body, list) else (body.get("items") or [] if isinstance(body, dict) else [])
    for item in items:
        item["color"] = _COLORS.get(item.get("status", ""), "grey")
        try:
            item["hourly_rate"] = float(item.get("hourly_rate") or 0)
            item["overstay_rate"] = float(item.get("overstay_rate") or 0)
        except (TypeError, ValueError):
            item["hourly_rate"] = 0
            item["overstay_rate"] = 0

    return jsonify({
        "items": items,
        "floor_id": floor_id,
        "vehicle_type_id": vehicle_type_id,
        "total": len(items),
    })


@slots_bp.get("/<int:slot_id>")
def get_slot(slot_id):
    status, body = ords_get(f"api/slots/{slot_id}")
    return ords_response((status, body))

"""Admin endpoints — proxied to ORDS.

Dashboard, master data, all bookings, wallet, slot control.
Identity (?actor_user_id / ?actor_role) is injected from the Flask session.
"""

from flask import Blueprint, jsonify, request
from src.core.security import require_admin, get_current_user
from src.services.ords import ords_get, ords_post, ords_put, ords_delete, ords_response, actor_from_session

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")
# Alias: POST /api/admin/qr/scan (same handler as /api/qr/scan — now ORDS-proxied)
from src.api.qr import scan as _qr_scan  # noqa: E402
admin_bp.add_url_rule("/qr/scan", "admin_qr_scan", _qr_scan, methods=["POST"])


# ---------------------------------------------------------------------------
# Dashboard KPIs
# ---------------------------------------------------------------------------
@admin_bp.get("/dashboard")
@require_admin
def dashboard():
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get("api/admin/dashboard",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


# ---------------------------------------------------------------------------
# All bookings
# ---------------------------------------------------------------------------
@admin_bp.get("/bookings")
@require_admin
def all_bookings():
    actor_user_id, actor_role = actor_from_session()
    params = request.args.to_dict()
    status_code, body = ords_get("api/admin/bookings", params=params,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


# ---------------------------------------------------------------------------
# Users (customers) management
# ---------------------------------------------------------------------------
@admin_bp.get("/users")
@require_admin
def list_users():
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get("api/admin/users",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@admin_bp.post("/users")
@require_admin
def create_customer():
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_post("api/admin/users", json=data,
                                  actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@admin_bp.get("/users/<int:user_id>")
@require_admin
def get_user(user_id):
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get(f"api/admin/users/{user_id}",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@admin_bp.put("/users/<int:user_id>")
@require_admin
def update_user(user_id):
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_put(f"api/admin/users/{user_id}", json=data,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@admin_bp.delete("/users/<int:user_id>")
@require_admin
def delete_user(user_id):
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_delete(f"api/admin/users/{user_id}",
                                    actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


# ---------------------------------------------------------------------------
# Wallet
# ---------------------------------------------------------------------------
@admin_bp.post("/users/<int:user_id>/wallet-adjustments")
@require_admin
def wallet_adjustment(user_id):
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_post(f"api/admin/users/{user_id}/wallet-adjustments", json=data,
                                  actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@admin_bp.get("/users/<int:user_id>/wallet")
@require_admin
def get_wallet(user_id):
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get(f"api/admin/users/{user_id}/wallet",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


# ---------------------------------------------------------------------------
# Slot control status (Admin: ACTIVE / ADMIN_RESERVED / MAINTENANCE only)
# ---------------------------------------------------------------------------
@admin_bp.patch("/slots/<int:slot_id>/control-status")
@require_admin
def set_slot_control_status(slot_id):
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_post(f"api/admin/slots/{slot_id}/control-status", json=data,
                                  actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


# ---------------------------------------------------------------------------
# Cancellation rules (Admin + Super Admin)
# ---------------------------------------------------------------------------
@admin_bp.get("/cancellation-rules")
@require_admin
def list_rules():
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get("api/admin/cancellation-rules",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@admin_bp.post("/cancellation-rules")
@require_admin
def create_rule():
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_post("api/admin/cancellation-rules", json=data,
                                  actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@admin_bp.put("/cancellation-rules/<int:rule_id>")
@require_admin
def update_rule(rule_id):
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_put(f"api/admin/cancellation-rules/{rule_id}", json=data,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@admin_bp.delete("/cancellation-rules/<int:rule_id>")
@require_admin
def delete_rule(rule_id):
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_delete(f"api/admin/cancellation-rules/{rule_id}",
                                    actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


# ---------------------------------------------------------------------------
# Master data: floors, vehicle types, slots
# ---------------------------------------------------------------------------
@admin_bp.get("/floors")
@require_admin
def list_floors():
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get("api/admin/floors",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@admin_bp.get("/vehicle-types")
@require_admin
def list_vehicle_types():
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get("api/admin/vehicle-types",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@admin_bp.get("/slots")
@require_admin
def list_slots():
    actor_user_id, actor_role = actor_from_session()
    params = request.args.to_dict()
    status_code, body = ords_get("api/admin/slots", params=params,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


# Backward-compatible aliases still referenced by older templates.
@admin_bp.get("/master/floors")
@require_admin
def master_floors():
    return list_floors()


@admin_bp.get("/master/vehicle-types")
@require_admin
def master_vehicle_types():
    return list_vehicle_types()


@admin_bp.get("/master/slots")
@require_admin
def master_slots():
    return list_slots()


@admin_bp.get("/master/users")
@require_admin
def master_users():
    return list_users()


@admin_bp.get("/master/cancellation-rules")
@require_admin
def master_rules():
    return list_rules()


@admin_bp.put("/master/floors/<int:floor_id>")
@require_admin
def master_update_floor(floor_id):
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_put(f"api/admin/master/floors/{floor_id}", json=data,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@admin_bp.put("/master/slots/<int:slot_id>/status")
@require_admin
def master_update_slot_status(slot_id):
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_put(f"api/admin/master/slots/{slot_id}/status", json=data,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))

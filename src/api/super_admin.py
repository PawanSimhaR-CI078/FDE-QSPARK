"""Super Admin endpoints — proxied to ORDS.

Admin management, floors, slots, analytics, system control.
Identity (?actor_user_id / ?actor_role) is injected from the Flask session.

"""

from flask import Blueprint, jsonify, request, make_response, current_app
from src.core.security import require_role
from src.services.ords import ords_get, ords_post, ords_put, ords_delete, ords_response, actor_from_session

super_admin_bp = Blueprint("super_admin", __name__, url_prefix="/api/super-admin")
# Alias: /api/super-admin/reports/occupancy.csv and /revenue.csv
from src.api.reports import occupancy_csv as _occ_csv, revenue_csv as _rev_csv  # noqa: E402
super_admin_bp.add_url_rule("/reports/occupancy.csv", "sa_occupancy_csv", _occ_csv, methods=["GET"])
super_admin_bp.add_url_rule("/reports/revenue.csv", "sa_revenue_csv", _rev_csv, methods=["GET"])


def _audit_placeholder():
    """Audit logging stays in Flask for super-admin write routes until ORDS
    handlers append audit_logs rows. For now, ORDS write handlers are the
    source of truth; Flask proxy passes through."""
    pass


# ---------------------------------------------------------------------------
# Admin management
# ---------------------------------------------------------------------------
@super_admin_bp.post("/admins")
@require_role("SUPER_ADMIN")
def create_admin():
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_post("api/super-admin/admins", json=data,
                                  actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@super_admin_bp.get("/admins")
@require_role("SUPER_ADMIN")
def list_admins():
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get("api/super-admin/admins",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@super_admin_bp.get("/admins/<int:user_id>")
@require_role("SUPER_ADMIN")
def get_admin(user_id):
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get(f"api/super-admin/admins/{user_id}",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@super_admin_bp.put("/admins/<int:user_id>")
@require_role("SUPER_ADMIN")
def update_admin(user_id):
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_put(f"api/super-admin/admins/{user_id}", json=data,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@super_admin_bp.delete("/admins/<int:user_id>")
@require_role("SUPER_ADMIN")
def delete_admin(user_id):
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_delete(f"api/super-admin/admins/{user_id}",
                                    actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@super_admin_bp.patch("/admins/<int:user_id>/status")
@require_role("SUPER_ADMIN")
def set_admin_status(user_id):
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_post(f"api/super-admin/admins/{user_id}/status", json=data,
                                  actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


# ---------------------------------------------------------------------------
# Wallet management (any user)
# ---------------------------------------------------------------------------
@super_admin_bp.post("/users/<int:user_id>/wallet-adjustments")
@require_role("SUPER_ADMIN")
def wallet_adjustment(user_id):
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_post(f"api/super-admin/users/{user_id}/wallet-adjustments",
                                  json=data, actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@super_admin_bp.get("/users/<int:user_id>/wallet")
@require_role("SUPER_ADMIN")
def get_wallet(user_id):
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get(f"api/super-admin/users/{user_id}/wallet",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


# ---------------------------------------------------------------------------
# Floor management
# ---------------------------------------------------------------------------
@super_admin_bp.post("/floors")
@require_role("SUPER_ADMIN")
def create_floor():
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_post("api/super-admin/floors", json=data,
                                  actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@super_admin_bp.put("/floors/<int:floor_id>")
@require_role("SUPER_ADMIN")
def update_floor(floor_id):
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    # The super-admin PUT handler fails with ORDS-25001; the master alias is live.
    status_code, body = ords_put(f"api/admin/master/floors/{floor_id}", json=data,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@super_admin_bp.delete("/floors/<int:floor_id>")
@require_role("SUPER_ADMIN")
def delete_floor(floor_id):
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_delete(f"api/super-admin/floors/{floor_id}",
                                    actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


# ---------------------------------------------------------------------------
# Slot management
# ---------------------------------------------------------------------------
@super_admin_bp.post("/floors/<int:floor_id>/slots")
@require_role("SUPER_ADMIN")
def create_slot(floor_id):
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_post(f"api/super-admin/floors/{floor_id}/slots", json=data,
                                  actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@super_admin_bp.put("/slots/<int:slot_id>")
@require_role("SUPER_ADMIN")
def update_slot(slot_id):
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_put(f"api/super-admin/slots/{slot_id}", json=data,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@super_admin_bp.delete("/slots/<int:slot_id>")
@require_role("SUPER_ADMIN")
def delete_slot(slot_id):
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_delete(f"api/super-admin/slots/{slot_id}",
                                    actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


# ---------------------------------------------------------------------------
# Super Admin booking control
# ---------------------------------------------------------------------------
@super_admin_bp.post("/bookings/<string:ref>/cancel")
@require_role("SUPER_ADMIN")
def cancel_any_booking(ref):
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_post(f"api/super-admin/bookings/{ref}/cancel",
                                  actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------
@super_admin_bp.get("/analytics/overview")
@require_role("SUPER_ADMIN")
def analytics_overview():
    actor_user_id, actor_role = actor_from_session()
    params = request.args.to_dict()
    status_code, body = ords_get("api/super-admin/analytics/overview", params=params,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@super_admin_bp.get("/analytics/overtime")
@require_role("SUPER_ADMIN")
def analytics_overtime():
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get("api/super-admin/analytics/overtime",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@super_admin_bp.get("/analytics/floor-heatmap")
@require_role("SUPER_ADMIN")
def analytics_floor_heatmap():
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get("api/super-admin/analytics/floor-heatmap",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@super_admin_bp.get("/analytics/revenue")
@require_role("SUPER_ADMIN")
def analytics_revenue():
    actor_user_id, actor_role = actor_from_session()
    params = request.args.to_dict()
    status_code, body = ords_get("api/super-admin/analytics/revenue", params=params,
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))

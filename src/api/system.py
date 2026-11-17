"""System status control endpoints — all proxied to ORDS."""

from flask import Blueprint, jsonify, request
from src.core.security import require_role
from src.services.ords import ords_get, ords_patch, ords_post, ords_response, actor_from_session

system_bp = Blueprint("system", __name__, url_prefix="/api/system")


@system_bp.get("/status")
def status():
    status_code, body = ords_get("api/system/status")
    return ords_response((status_code, body))


@system_bp.get("/super-admin/session")
@require_role("SUPER_ADMIN")
def get_session_policy():
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get("api/system/super-admin/session",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@system_bp.patch("/super-admin/session")
@require_role("SUPER_ADMIN")
def set_session_policy():
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_patch("api/system/super-admin/session", json=data,
                                   actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@system_bp.patch("/super-admin/system/status")
@require_role("SUPER_ADMIN")
def set_status():
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status_code, body = ords_patch("api/system/super-admin/system/status", json=data,
                                   actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))

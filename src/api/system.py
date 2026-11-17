"""System status control endpoints — all proxied to ORDS."""

from flask import Blueprint, jsonify, request
from src.core import rbac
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


# ---------------------------------------------------------------- page access
_NOT_DEPLOYED = ("The page-access ORDS handler is not deployed yet. Run "
                 "oracle/08e_ords_page_access.sql in SQL Developer, then reload this page.")


def _page_access_response(resp):
    """Map ORDS 404 (template missing) to an actionable message."""
    status_code, _body = resp
    if status_code == 404:
        return jsonify({"error": _NOT_DEPLOYED, "code": 503, "deployed": False}), 503
    return ords_response(resp)


@system_bp.get("/page-access")
@require_role("SUPER_ADMIN")
def get_page_access():
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get("api/system/page-access",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return _page_access_response((status_code, body))


@system_bp.patch("/page-access")
@require_role("SUPER_ADMIN")
def set_page_access():
    """Validate the batch shape, forward to ORDS, drop the cache on success.

    Oracle is the authority: it re-checks the caller's role, the legal
    page/role pairs and the "at least one page per role" rule.
    """
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    changes = data.get("changes")
    if not isinstance(changes, list) or not changes:
        return jsonify({"error": "changes must be a non-empty list", "code": 400}), 400
    for item in changes:
        if not isinstance(item, dict) or not {"page_key", "role", "enabled"} <= set(item):
            return jsonify({"error": "each change needs page_key, role and enabled",
                            "code": 400}), 400

    status_code, body = ords_patch("api/system/page-access", json={"changes": changes},
                                   actor_user_id=actor_user_id, actor_role=actor_role)
    if status_code == 200 and isinstance(body, dict) and not body.get("error"):
        rbac.invalidate()
    return _page_access_response((status_code, body))

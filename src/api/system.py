"""System status control endpoints — all proxied to ORDS."""

import os

from flask import Blueprint, jsonify, request, session
from src.core import rbac
from src.core.security import authenticate_user, require_role
from src.services.ords import ords_get, ords_patch, ords_response, actor_from_session

system_bp = Blueprint("system", __name__, url_prefix="/api/system")


def _confirmation_failed():
    return jsonify({"error": "Confirmation failed", "code": 403}), 403


def _confirm_sensitive_action(target):
    data = request.get_json(silent=True) or {}
    if data.get("confirm_word") != target:
        return False
    password = data.get("password")
    if not isinstance(password, str) or not password:
        return False
    user = authenticate_user(session.get("username"), password)
    return (isinstance(user, dict) and user.get("user_id") == session.get("user_id")
            and user.get("role") == "SUPER_ADMIN")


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
    data = request.get_json(silent=True) or {}
    if not _confirm_sensitive_action(data.get("system_status")):
        return _confirmation_failed()
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_patch(
        "api/system/super-admin/system/status",
        json={"system_status": data.get("system_status")},
        actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@system_bp.get("/super-admin/write-backend")
@require_role("SUPER_ADMIN")
def get_write_backend():
    override = (os.getenv("WRITE_BACKEND") or "").strip().upper()
    if override in ("ORDS", "OIC"):
        return jsonify({"write_backend": override, "env_override": True,
                        "stored_write_backend": None})
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get("api/system/super-admin/write-backend",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    if status_code == 200 and isinstance(body, dict) and not body.get("error"):
        body["env_override"] = False
        body["stored_write_backend"] = body.get("write_backend")
    return ords_response((status_code, body))


@system_bp.get("/super-admin/audit-log")
@require_role("SUPER_ADMIN")
def get_audit_log():
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_get("api/system/super-admin/audit-log",
                                 actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status_code, body))


@system_bp.patch("/super-admin/write-backend")
@require_role("SUPER_ADMIN")
def set_write_backend():
    data = request.get_json(silent=True) or {}
    target = (data.get("write_backend") or "").strip().upper()
    if target not in ("ORDS", "OIC"):
        return jsonify({"error": "write_backend must be ORDS or OIC", "code": 400}), 400
    if not _confirm_sensitive_action(target):
        return _confirmation_failed()
    actor_user_id, actor_role = actor_from_session()
    status_code, body = ords_patch("api/system/super-admin/write-backend",
                                   json={"write_backend": target},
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

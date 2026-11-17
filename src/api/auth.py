"""Authentication endpoints with real database validation."""

from flask import Blueprint, request, jsonify, session, current_app, redirect
from src.core.security import (
    authenticate_user,
    login_user,
    logout_user,
    get_current_user,
    require_login,
    require_role,
)
from src.services.ords import ords_get, ords_patch, ords_response, actor_from_session
from src.core import rbac

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/login")
def login():
    """Customer / Admin / Super Admin login.

    Supports both JSON (API) and form data (HTML form).
    Role is loaded from the database, never trusted from frontend.
    """
    if request.is_json:
        data = request.get_json(silent=True) or {}
    else:
        data = request.form

    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        if request.is_json:
            return jsonify({"error": "Username and password required", "code": 400}), 400
        return redirect("/login?error=empty_credentials")

    user = authenticate_user(username, password)
    if user is None:
        current_app.logger.warning(
            "Authentication failed for username=%r from %s", username, request.remote_addr
        )
        if request.is_json:
            return jsonify({"error": "Invalid username/email or password", "code": 401}), 401
        return redirect("/login?error=invalid_credentials")

    login_user(user)
    current_app.logger.info("Login ok: user_id=%s role=%s", user["user_id"], user["role"])
    if request.is_json:
        return jsonify(
            {
                "user": {
                    "user_id": user["user_id"],
                    "username": user["username"],
                    "email": user["email"],
                    "full_name": user["full_name"],
                    "role": user["role"],
                    "wallet_balance": float(user["wallet_balance"]),
                    "phone": user.get("phone"),
                },
            }
        )
    return redirect(rbac.landing_path(user["role"]) or "/")


@auth_bp.get("/me")
@require_login
def me():
    """Get current user details (fresh from ORDS)."""
    user = get_current_user()
    actor_user_id, actor_role = actor_from_session()
    status, body = ords_get("api/auth/me",
                            actor_user_id=actor_user_id, actor_role=actor_role)
    if status == 200 and isinstance(body, dict) and not body.get("error"):
        return jsonify(body)
    return jsonify(user)


@auth_bp.patch("/me")
@require_login
def update_me():
    """Self-service update of contact details only."""
    data = request.get_json(silent=True) or {}
    user = get_current_user()
    allowed = {}
    if "full_name" in data:
        full_name = (data.get("full_name") or "").strip()
        if not full_name:
            return jsonify({"error": "full_name cannot be empty", "code": 400}), 400
        allowed["full_name"] = full_name
    if "phone" in data:
        phone = (data.get("phone") or "").strip()
        if not phone.isdigit() or len(phone) != 10:
            return jsonify({"error": "phone must be 10 digits", "code": 400}), 400
        allowed["phone"] = phone
    if "gender" in data:
        gender = data.get("gender")
        if gender not in (None, "", "MALE", "FEMALE", "OTHER", "PREFER_NOT_TO_SAY"):
            return jsonify({"error": "Invalid gender", "code": 400}), 400
        allowed["gender"] = gender or None
    if "company_name" in data:
        allowed["company_name"] = (data.get("company_name") or "").strip() or None
    if not allowed:
        return jsonify({"error": "No updatable fields", "code": 400}), 400

    actor_user_id, actor_role = actor_from_session()
    status, body = ords_patch("api/auth/me", json=allowed,
                              actor_user_id=actor_user_id, actor_role=actor_role)
    if status != 200 or not isinstance(body, dict) or body.get("error"):
        code = body.get("code") if isinstance(body, dict) else 500
        return jsonify({"error": body.get("error", "Could not update profile") if isinstance(body, dict) else "Could not update profile",
                        "code": code or 500}), code or 500
    return jsonify(body)


@auth_bp.post("/session/end")
@require_login
def end_session():
    """Best-effort tab-close session termination."""
    session.clear()
    return jsonify({"ok": True})


@auth_bp.post("/logout")
@require_login
def logout():
    """Logout the current user; HTML form posts return to the sign-in page."""
    logout_user()
    if request.is_json or request.accept_mimetypes.best == "application/json":
        return jsonify({"message": "Logged out"})
    return redirect("/login")

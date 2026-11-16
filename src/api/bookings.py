"""Booking lifecycle endpoints — all proxied to ORDS.

Hold, confirm, cancel, get, my bookings, wallet transactions.
Identity (?actor_user_id / ?actor_role) is injected from the Flask session.
"""

from flask import Blueprint, jsonify, request, session
from src.services.ords import ords_get, ords_post, ords_response, actor_from_session

bookings_bp = Blueprint("bookings", __name__, url_prefix="/api/bookings")


def _require_auth():
    """Return 401 response if no user in session, else None."""
    actor_user_id, _ = actor_from_session()
    if actor_user_id is None:
        return jsonify({"error": "Authentication required", "code": 401}), 401
    return None


@bookings_bp.post("/hold")
def hold():
    err = _require_auth()
    if err:
        return err
    actor_user_id, actor_role = actor_from_session()
    data = request.get_json(silent=True) or {}
    status, body = ords_post("api/bookings/hold", json=data,
                             actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status, body))


@bookings_bp.post("/<string:ref>/confirm")
def confirm(ref):
    err = _require_auth()
    if err:
        return err
    actor_user_id, actor_role = actor_from_session()
    status, body = ords_post(f"api/bookings/{ref}/confirm",
                             actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status, body))


@bookings_bp.post("/<string:ref>/cancel")
def cancel(ref):
    err = _require_auth()
    if err:
        return err
    actor_user_id, actor_role = actor_from_session()
    status, body = ords_post(f"api/bookings/{ref}/cancel",
                             actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status, body))


@bookings_bp.get("/<string:ref>")
def get_booking(ref):
    err = _require_auth()
    if err:
        return err
    actor_user_id, actor_role = actor_from_session()
    status, body = ords_get(f"api/bookings/{ref}",
                            actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status, body))


@bookings_bp.get("/my")
def my_bookings():
    err = _require_auth()
    if err:
        return err
    actor_user_id, actor_role = actor_from_session()
    status, body = ords_get("api/bookings/my",
                            actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status, body))


@bookings_bp.get("/wallet/transactions/me")
def my_wallet_transactions():
    err = _require_auth()
    if err:
        return err
    actor_user_id, actor_role = actor_from_session()
    status, body = ords_get("api/bookings/wallet/transactions/me",
                            actor_user_id=actor_user_id, actor_role=actor_role)
    return ords_response((status, body))

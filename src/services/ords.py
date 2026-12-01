"""ORDS (Oracle REST Data Services) proxy.

Calls the qsparking.api.v3 module instead of touching SQLite directly.
Configuration comes from ORDS_BASE_URL, e.g.
    ORDS_BASE_URL=https://<host>/ords/nov_2026_batch
Read at call time so .env load order does not matter.

Every ORDS response is HTTP 200 with a `code` key in the JSON body.
The Flask proxy maps `code` -> real HTTP status via ords_response().
Identity (?actor_user_id / ?actor_role) is injected from the Flask session.
"""

import os
from datetime import datetime, timezone
from typing import Any, Optional, Tuple

import requests
from flask import g, has_app_context, has_request_context, jsonify, request, session

from src.services import oic

DEFAULT_TIMEOUT = 30
_BACKEND_ATTR = "_qspark_write_backend"
# Control plane stays on ORDS so a broken OIC cannot lock the Super Admin out.
_ORDS_ONLY = frozenset({
    "api/auth/login",
    "api/system/page-access",
    "api/system/super-admin/system/status",
    "api/system/super-admin/write-backend",
})


def _write_backend() -> str:
    """Resolve the write backend once per request; bad values fail closed."""
    if has_app_context():
        cached = getattr(g, _BACKEND_ATTR, None)
        if cached:
            return cached
    override = (os.getenv("WRITE_BACKEND") or "").strip().upper()
    if override in ("ORDS", "OIC"):
        resolved = override
    else:
        status, body = ords_get(
            "api/system/super-admin/write-backend",
            headers={"X-QSPARK-Internal-Token": os.getenv("QSPARK_INTERNAL_TOKEN", "")},
        )
        value = body.get("write_backend") if status == 200 and isinstance(body, dict) else None
        resolved = value if value in ("ORDS", "OIC") else "ORDS"
    if has_app_context():
        setattr(g, _BACKEND_ATTR, resolved)
    return resolved


def _oic_result(verb, path, json, actor_user_id, actor_role):
    if path.lstrip("/") in _ORDS_ONLY or _write_backend() != "OIC":
        return None
    return oic.call(verb, path, json=json,
                    actor_user_id=actor_user_id, actor_role=actor_role)


def _base_url() -> str:
    base = (os.getenv("ORDS_BASE_URL") or "").rstrip("/")
    if not base:
        raise RuntimeError(
            "ORDS_BASE_URL is not set. Add it to .env, e.g. "
            "ORDS_BASE_URL=https://<host>/ords/nov_2026_batch"
        )
    return base


def _url(path: str) -> str:
    return f"{_base_url()}/qsparking/api/v3/{path.lstrip('/')}"


def _split(resp: requests.Response) -> Tuple[int, Any]:
    try:
        return resp.status_code, resp.json()
    except ValueError:
        return resp.status_code, resp.text


def _inject_actor(params: Optional[dict], actor_user_id: Optional[int],
                  actor_role: Optional[str]) -> dict:
    """Add actor_user_id / actor_role query params for ORDS identity."""
    if params is None:
        params = {}
    if actor_user_id is not None:
        params["actor_user_id"] = actor_user_id
    if actor_role is not None:
        params["actor_role"] = actor_role
    return params


def actor_from_session() -> Tuple[Optional[int], Optional[str]]:
    """Return (actor_user_id, actor_role) from Flask session, or (None, None)."""
    return session.get("user_id"), session.get("role")


def ords_get(path: str, params: Optional[dict] = None,
             actor_user_id: Optional[int] = None,
             actor_role: Optional[str] = None,
             headers: Optional[dict] = None) -> Tuple[int, Any]:
    """GET an ORDS path. Returns (status_code, json_or_text). Never raises."""
    try:
        params = _inject_actor(params, actor_user_id, actor_role)
        return _split(requests.get(_url(path), params=params, headers=headers,
                                   timeout=DEFAULT_TIMEOUT))
    except Exception as exc:
        return 0, str(exc)


def ords_post(path: str, json: Optional[dict] = None,
              params: Optional[dict] = None,
              actor_user_id: Optional[int] = None,
              actor_role: Optional[str] = None,
              headers: Optional[dict] = None) -> Tuple[int, Any]:
    """POST an ORDS path. Returns (status_code, json_or_text). Never raises."""
    routed = _oic_result("POST", path, json, actor_user_id, actor_role)
    if routed is not None:
        return routed
    try:
        params = _inject_actor(params, actor_user_id, actor_role)
        return _split(requests.post(_url(path), json=json, params=params,
                                    headers=headers, timeout=DEFAULT_TIMEOUT))
    except Exception as exc:
        return 0, str(exc)


def ords_put(path: str, json: Optional[dict] = None,
             params: Optional[dict] = None,
             actor_user_id: Optional[int] = None,
             actor_role: Optional[str] = None) -> Tuple[int, Any]:
    """PUT an ORDS path. Returns (status_code, json_or_text). Never raises."""
    routed = _oic_result("PUT", path, json, actor_user_id, actor_role)
    if routed is not None:
        return routed
    try:
        params = _inject_actor(params, actor_user_id, actor_role)
        return _split(requests.put(_url(path), json=json, params=params,
                                   timeout=DEFAULT_TIMEOUT))
    except Exception as exc:
        return 0, str(exc)


def ords_patch(path: str, json: Optional[dict] = None,
               params: Optional[dict] = None,
               actor_user_id: Optional[int] = None,
               actor_role: Optional[str] = None,
               headers: Optional[dict] = None) -> Tuple[int, Any]:
    """PATCH an ORDS path. Returns (status_code, json_or_text). Never raises."""
    routed = _oic_result("PATCH", path, json, actor_user_id, actor_role)
    if routed is not None:
        return routed
    try:
        params = _inject_actor(params, actor_user_id, actor_role)
        return _split(requests.patch(_url(path), json=json, params=params,
                                    headers=headers, timeout=DEFAULT_TIMEOUT))
    except Exception as exc:
        return 0, str(exc)


def ords_delete(path: str, params: Optional[dict] = None,
                actor_user_id: Optional[int] = None,
                actor_role: Optional[str] = None,
              headers: Optional[dict] = None) -> Tuple[int, Any]:
    """DELETE an ORDS path. Returns (status_code, json_or_text). Never raises."""
    routed = _oic_result("DELETE", path, None, actor_user_id, actor_role)
    if routed is not None:
        return routed
    try:
        params = _inject_actor(params, actor_user_id, actor_role)
        return _split(requests.delete(_url(path), params=params,
                                      timeout=DEFAULT_TIMEOUT))
    except Exception as exc:
        return 0, str(exc)


_RECENCY_FIELDS = ("created_at", "updated_at", "entry_time", "exit_time",
                   "scan_time", "booked_from")


def _recency(row: dict) -> datetime:
    """Latest booking/scan timestamp present on a row; missing values sort last."""
    latest = None
    for field in _RECENCY_FIELDS:
        value = row.get(field)
        if not value:
            continue
        try:
            stamp = datetime.fromisoformat(str(value).strip().replace(" ", "T", 1).replace("Z", "+00:00"))
        except ValueError:
            continue
        if stamp.tzinfo:
            stamp = stamp.astimezone(timezone.utc).replace(tzinfo=None)
        if latest is None or stamp > latest:
            latest = stamp
    return latest or datetime.min


def _newest_first(body: Any) -> Any:
    """Sort any timestamped collection newest-first, without touching scalars."""
    if isinstance(body, list):
        if body and all(isinstance(row, dict) for row in body):
            return sorted(body, key=_recency, reverse=True)
        return body
    if isinstance(body, dict):
        ordered = dict(body)
        for key, value in ordered.items():
            if isinstance(value, list) and any(
                    isinstance(row, dict) and _recency(row) != datetime.min for row in value):
                ordered[key] = _newest_first(value)
        return ordered
    return body


_FLOOR_PATHS = frozenset({
    "/api/admin/floors", "/api/admin/master/floors", "/api/slots/floors",
})
_RULE_PATHS = frozenset({
    "/api/admin/cancellation-rules", "/api/admin/master/cancellation-rules",
})
_USER_PATHS = frozenset({"/api/admin/users", "/api/admin/master/users"})
_USER_STATUS_RANK = {"ACTIVE": 0, "PENDING": 1, "BLOCKED": 1, "DELETED": 2}


def _floor_key(row: dict) -> tuple:
    code = str(row.get("floor_code") or "")
    prefix = code.rstrip("0123456789")
    digits = code[len(prefix):]
    group = 0 if prefix.upper() == "B" else 1 if prefix.upper().startswith("OIC") else 2
    return (group, int(digits) if digits.isdigit() else 0, code)


def _rule_key(row: dict) -> tuple:
    value = row.get("is_active")
    active = value is True or value == 1 or str(value).upper() in ("1", "Y", "TRUE", "YES")
    return (0 if active else 1, str(row.get("rule_code") or ""))


def _user_rank(row: dict) -> int:
    return _USER_STATUS_RANK.get(str(row.get("account_status") or "").upper(), 3)


def _hierarchy_order(body: Any) -> Any:
    """Re-order untimestamped lists whose source order is not meaningful."""
    if not has_request_context():
        return body
    path = request.path.rstrip("/")
    if path in _FLOOR_PATHS:
        sorter = lambda rows: sorted(rows, key=_floor_key)
    elif path in _RULE_PATHS:
        sorter = lambda rows: sorted(rows, key=_rule_key)
    elif path in _USER_PATHS:
        sorter = lambda rows: sorted(sorted(rows, key=_recency, reverse=True), key=_user_rank)
    else:
        return body
    if isinstance(body, dict) and isinstance(body.get("items"), list):
        ordered = dict(body)
        ordered["items"] = sorter(body["items"])
        return ordered
    if isinstance(body, list):
        return sorter(body)
    return body


def ords_response(resp: Tuple[int, Any]) -> Tuple[Any, int]:
    """Convert ORDS (status_code, body) to Flask (jsonify(body), http_status).

    ORDS always returns HTTP 200 with a `code` key in the JSON body.
    The Flask proxy maps `code` -> real HTTP status. Network failures
    (status 0), non-200 ORDS status, or non-JSON bodies (e.g. ORDS 555 HTML
    error page) return 502 instead of passing HTML through as 200.

    Custom error messages based on ORDS error code and message content.
    """
    status, body = resp
    if status == 0:
        return jsonify({"error": body, "code": 502, "ords_status": 0}), 502
    if status != 200 or not isinstance(body, (dict, list)):
        return jsonify({"error": "ORDS error", "code": 502, "ords_status": status}), 502
    body = _hierarchy_order(_newest_first(body))
    # Collection-query / bare-object handlers may omit the `code` key.
    if isinstance(body, dict) and "code" not in body:
        return jsonify(body), 200
    if isinstance(body, list):
        return jsonify(body), 200
    return jsonify(body), int(body["code"])

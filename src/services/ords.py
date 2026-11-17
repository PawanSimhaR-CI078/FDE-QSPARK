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
from typing import Any, Optional, Tuple

import requests
from flask import jsonify, session

DEFAULT_TIMEOUT = 30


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
    try:
        params = _inject_actor(params, actor_user_id, actor_role)
        return _split(requests.delete(_url(path), params=params,
                                      timeout=DEFAULT_TIMEOUT))
    except Exception as exc:
        return 0, str(exc)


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
    # Collection-query / bare-object handlers may omit the `code` key.
    if isinstance(body, dict) and "code" not in body:
        return jsonify(body), 200
    if isinstance(body, list):
        return jsonify(body), 200
    return jsonify(body), int(body["code"])

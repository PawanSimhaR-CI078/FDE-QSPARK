"""OIC pass-through client for write calls.

Flask keeps session, CSRF, login and the system control plane on ORDS. Every
other write may be sent here when the WRITE_BACKEND setting is OIC. The
operation registry mirrors VERSION 3.0/OIC details/06-integration-map-revised.md.
"""

import json
import os
import re
import threading
import time

import requests

PROJECT = "QSPARK_MANAGEMENT_SYSTEM"
DEFAULT_TIMEOUT = 30
_monotonic = time.monotonic  # replaced by the test clock fixture
_loads = json.loads

# (Flask verb, Flask ORDS path pattern, OIC integration, OIC verb, OIC resource)
_OPERATIONS = [
    ("POST", "api/auth/login", "QSPARK_AUTH_V1", "POST", "/auth/login"),
    ("PATCH", "api/auth/me", "QSPARK_AUTH_V1", "PATCH", "/auth/me"),
    ("POST", "api/bookings/hold", "QSPARK_BOOKING_WRITES_V1", "POST", "/bookings/hold"),
    ("POST", "api/bookings/:ref/confirm", "QSPARK_BOOKING_WRITES_V1", "POST", "/bookings/{ref}/confirm"),
    ("POST", "api/bookings/:ref/cancel", "QSPARK_BOOKING_WRITES_V1", "POST", "/bookings/{ref}/cancel"),
    ("POST", "api/qr/scan", "QSPARK_BOOKING_WRITES_V1", "POST", "/qr/scan"),
    ("POST", "api/admin/qr/scan", "QSPARK_BOOKING_WRITES_V1", "POST", "/admin/qr/scan"),
    ("POST", "api/admin/users", "QSPARK_ADMIN_USERS_V1", "POST", "/admin/users"),
    ("PUT", "api/admin/users/:user_id", "QSPARK_ADMIN_USERS_V1", "PUT", "/admin/users/{user_id}"),
    ("DELETE", "api/admin/users/:user_id", "QSPARK_ADMIN_USERS_V1", "DELETE", "/admin/users/{user_id}"),
    ("POST", "api/admin/users/:user_id/wallet-adjustments", "QSPARK_ADMIN_USERS_V1", "POST", "/admin/users/{user_id}/wallet-adjustments"),
    ("POST", "api/admin/slots/:slot_id/control-status", "QSPARK_ADMIN_CONFIG_V1", "PATCH", "/admin/slots/{slot_id}/control-status"),
    ("PUT", "api/admin/master/floors/:floor_id", "QSPARK_ADMIN_CONFIG_V1", "PUT", "/admin/master/floors/{floor_id}"),
    ("PUT", "api/admin/master/slots/:slot_id/status", "QSPARK_ADMIN_CONFIG_V1", "PUT", "/admin/master/slots/{slot_id}/status"),
    ("POST", "api/admin/cancellation-rules", "QSPARK_ADMIN_CONFIG_V1", "POST", "/admin/cancellation-rules"),
    ("PUT", "api/admin/cancellation-rules/:rule_id", "QSPARK_ADMIN_CONFIG_V1", "PUT", "/admin/cancellation-rules/{rule_id}"),
    ("DELETE", "api/admin/cancellation-rules/:rule_id", "QSPARK_ADMIN_CONFIG_V1", "DELETE", "/admin/cancellation-rules/{rule_id}"),
    ("POST", "api/super-admin/admins", "QSPARK_SUPER_ADMIN_ADMINS_V1", "POST", "/super-admin/admins"),
    ("PUT", "api/super-admin/admins/:user_id", "QSPARK_SUPER_ADMIN_ADMINS_V1", "PUT", "/super-admin/admins/{user_id}"),
    ("DELETE", "api/super-admin/admins/:user_id", "QSPARK_SUPER_ADMIN_ADMINS_V1", "DELETE", "/super-admin/admins/{user_id}"),
    ("POST", "api/super-admin/admins/:user_id/status", "QSPARK_SUPER_ADMIN_ADMINS_V1", "PATCH", "/super-admin/admins/{user_id}/status"),
    ("POST", "api/super-admin/users/:user_id/wallet-adjustments", "QSPARK_SUPER_ADMIN_INFRA_V1", "POST", "/super-admin/users/{user_id}/wallet-adjustments"),
    ("POST", "api/super-admin/floors", "QSPARK_SUPER_ADMIN_INFRA_V1", "POST", "/super-admin/floors"),
    ("PUT", "api/super-admin/floors/:floor_id", "QSPARK_SUPER_ADMIN_INFRA_V1", "PUT", "/super-admin/floors/{floor_id}"),
    ("DELETE", "api/super-admin/floors/:floor_id", "QSPARK_SUPER_ADMIN_INFRA_V1", "DELETE", "/super-admin/floors/{floor_id}"),
    ("POST", "api/super-admin/floors/:floor_id/slots", "QSPARK_SUPER_ADMIN_INFRA_V1", "POST", "/super-admin/floors/{floor_id}/slots"),
    ("PUT", "api/super-admin/slots/:slot_id", "QSPARK_SUPER_ADMIN_INFRA_V1", "PUT", "/super-admin/slots/{slot_id}"),
    ("DELETE", "api/super-admin/slots/:slot_id", "QSPARK_SUPER_ADMIN_INFRA_V1", "DELETE", "/super-admin/slots/{slot_id}"),
    ("POST", "api/super-admin/bookings/:ref/cancel", "QSPARK_SUPER_ADMIN_INFRA_V1", "POST", "/super-admin/bookings/{ref}/cancel"),
    ("PATCH", "api/system/super-admin/session", "QSPARK_SUPER_ADMIN_INFRA_V1", "PATCH", "/system/super-admin/session"),
    ("PATCH", "api/system/super-admin/system/status", "QSPARK_SUPER_ADMIN_INFRA_V1", "PATCH", "/system/super-admin/system/status"),
]


def _compile(pattern):
    names = []
    parts = []
    for segment in pattern.split("/"):
        if segment.startswith(":"):
            names.append(segment[1:])
            parts.append(r"(?P<" + segment[1:] + r">[^/]+)")
        else:
            parts.append(re.escape(segment))
    return re.compile("^" + "/".join(parts) + "$"), names


_REGISTRY = {}
for _verb, _path, _integration, _oic_verb, _resource in _OPERATIONS:
    _regex, _names = _compile(_path)
    _REGISTRY.setdefault(_verb, []).append((_regex, _names, _integration, _oic_verb, _resource))

_token_cache = {"value": None, "expires_at": 0.0}
_token_lock = threading.Lock()


def _base_url():
    base = (os.getenv("OIC_BASE_URL") or "").rstrip("/")
    if not base:
        raise RuntimeError("OIC_BASE_URL is not set")
    return base


def _match(verb, path):
    for regex, names, integration, oic_verb, resource in _REGISTRY.get(verb.upper(), []):
        found = regex.match(path.lstrip("/"))
        if not found:
            continue
        return integration, oic_verb, resource.format(**{n: found.group(n) for n in names})
    return None


def _clear_token():
    with _token_lock:
        _token_cache["value"] = None
        _token_cache["expires_at"] = 0.0


def _token(force=False):
    with _token_lock:
        cached = _token_cache["value"]
        if not force and cached and _monotonic() < _token_cache["expires_at"]:
            return cached
    token_url = (os.getenv("OIC_TOKEN_URL") or "").strip()
    if not token_url:
        raise RuntimeError("OIC_TOKEN_URL is not set")
    data = {
        "grant_type": "client_credentials",
        "scope": os.getenv("OIC_SCOPE", ""),
    }
    auth = (os.getenv("OIC_CLIENT_ID", ""), os.getenv("OIC_CLIENT_SECRET", ""))
    resp = requests.post(token_url, data=data, auth=auth, timeout=DEFAULT_TIMEOUT)
    if resp.status_code != 200:
        return None
    payload = resp.json()
    token = payload.get("access_token") if isinstance(payload, dict) else None
    if not token:
        return None
    expires_at = _monotonic() + int(payload.get("expires_in") or 0) - 60
    with _token_lock:
        _token_cache["value"] = token
        _token_cache["expires_at"] = expires_at
    return token


def _send(url, verb, payload, token, actor_user_id):
    headers = {"Authorization": "Bearer " + token}
    internal_token = os.getenv("QSPARK_INTERNAL_TOKEN", "")
    if internal_token:
        headers["X-QSPARK-Internal-Token"] = internal_token
    if actor_user_id is not None:
        headers["X-QSPARK-Actor-Id"] = str(actor_user_id)
    kwargs = {"headers": headers, "timeout": DEFAULT_TIMEOUT}
    if payload is not None:
        headers["Content-Type"] = "application/json"
        kwargs["json"] = payload
    return getattr(requests, verb.lower())(url, **kwargs)


def call(verb, path, json=None, actor_user_id=None, actor_role=None):
    """Send a mapped write to OIC and return (status, body) like ords_* calls."""
    mapped = _match(verb, path)
    if mapped is None:
        return 502, {"error": "OIC operation not mapped: " + path, "code": 502}
    integration, oic_verb, resource = mapped
    url = (f"{_base_url()}/ic/api/integration/v2/flows/rest/project/"
           f"{PROJECT}/{integration}/1.0{resource}")
    try:
        token = _token()
        if not token:
            return 502, {"error": "OIC token unavailable", "code": 502}
        resp = _send(url, oic_verb, json, token, actor_user_id)
        if resp.status_code == 401:
            _clear_token()
            token = _token(force=True)
            if not token:
                return 502, {"error": "OIC token unavailable", "code": 502}
            resp = _send(url, oic_verb, json, token, actor_user_id)
        if resp.status_code != 200:
            return resp.status_code, {"error": "OIC error", "code": resp.status_code}
        envelope = resp.json()
        data = envelope.get("data") if isinstance(envelope, dict) else None
        if not isinstance(data, str):
            return 502, {"error": "OIC response missing data", "code": 502}
        try:
            body = _loads(data)
        except ValueError:
            return 502, {"error": "OIC response data is not JSON", "code": 502}
        return 200, body
    except Exception as exc:
        return 502, {"error": "OIC request failed: " + type(exc).__name__, "code": 502}


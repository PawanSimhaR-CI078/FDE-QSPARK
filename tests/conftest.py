"""Shared fixtures for the write-backend and step-up tests.

Everything is in-memory: requests is replaced with a recording fake and the
real .env file is never read or written by these fixtures.
"""

import json
import re
import time
from urllib.parse import urlparse

import pytest
import requests
from werkzeug.security import generate_password_hash

from app import create_app

ORDS_BASE = "https://ords.test/ords/nov_2026_batch"
OIC_BASE = "https://oic.test"
TOKEN_PATH = "/oauth2/token"
TEST_PASSWORD = "right-password"
PASSWORD_HASH = generate_password_hash(TEST_PASSWORD)


class FakeResponse:
    def __init__(self, payload=None, status_code=200, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self):
        if self._payload is None:
            raise ValueError("no JSON body")
        return self._payload


class FakeTransport:
    """Records requests and returns queued responses keyed by method + path tail."""

    def __init__(self):
        self.calls = []
        self.responses = {}

    def set(self, method, tail, response):
        self.responses[(method.upper(), tail)] = response

    def call(self, method, url, **kwargs):
        parsed = urlparse(url)
        path = parsed.path
        marker = "/qsparking/api/v3/"
        if marker in path:
            tail = path.split(marker, 1)[1]
        elif "/1.0/" in path:
            tail = path.split("/1.0/", 1)[1].lstrip("/")
        else:
            tail = path
        self.calls.append({
            "method": method.upper(),
            "url": url,
            "path": path,
            "tail": tail,
            "params": kwargs.get("params"),
            "json": kwargs.get("json"),
            "data": kwargs.get("data"),
            "headers": kwargs.get("headers") or {},
            "auth": kwargs.get("auth"),
        })
        return self._response(method, tail, path)

    def _response(self, method, tail, path):
        key = (method.upper(), tail)
        if key in self.responses:
            value = self.responses[key]
            if isinstance(value, list):
                return value.pop(0) if len(value) > 1 else value[0]
            return value
        if method == "GET" and tail == "api/auth/me":
            return FakeResponse({"user_id": 1, "username": "superadmin",
                                 "role": "SUPER_ADMIN", "account_status": "ACTIVE",
                                 "wallet_balance": 100.0})
        if method == "GET" and tail == "api/system/status":
            return FakeResponse({"system_status": "ONLINE"})
        if method == "POST" and tail == "api/auth/login":
            return FakeResponse({"user_id": 1, "username": "superadmin",
                                 "role": "SUPER_ADMIN", "account_status": "ACTIVE",
                                 "password_hash": PASSWORD_HASH,
                                 "wallet_balance": 100.0})
        if path == TOKEN_PATH:
            return FakeResponse({"access_token": "tok-1", "expires_in": 3600})
        if "/1.0/" in path:
            return FakeResponse({"data": json.dumps({"ok": True})})
        return FakeResponse({"code": 200, "ok": True})

    def write_calls(self):
        return [c for c in self.calls if c["method"] in ("POST", "PUT", "PATCH", "DELETE")]

    def calls_to(self, tail):
        return [c for c in self.calls if c["tail"] == tail]


@pytest.fixture
def env(monkeypatch):
    import importlib
    oic = importlib.import_module("src.services.oic")
    with oic._token_lock:
        oic._token_cache.update(value=None, expires_at=0.0)
    monkeypatch.delenv("WRITE_BACKEND", raising=False)
    monkeypatch.setenv("ORDS_BASE_URL", ORDS_BASE)
    monkeypatch.setenv("OIC_BASE_URL", OIC_BASE)
    monkeypatch.setenv("OIC_TOKEN_URL", OIC_BASE + TOKEN_PATH)
    monkeypatch.setenv("OIC_CLIENT_ID", "client-id")
    monkeypatch.setenv("OIC_CLIENT_SECRET", "client-secret")
    monkeypatch.setenv("OIC_SCOPE", "qspark.write")
    monkeypatch.setenv("QSPARK_INTERNAL_TOKEN", "internal-token")
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    return monkeypatch


@pytest.fixture
def fake_transport(monkeypatch):
    transport = FakeTransport()
    for name in ("get", "post", "put", "patch", "delete"):
        method = name.upper()
        monkeypatch.setattr(requests, name,
                            lambda url, _m=method, **kw: transport.call(_m, url, **kw))
    return transport


@pytest.fixture
def app(env, fake_transport):
    application = create_app()
    application.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    return application


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def secure_client(env, fake_transport):
    application = create_app()
    application.config.update(TESTING=True, WTF_CSRF_ENABLED=True)
    return application.test_client()


@pytest.fixture
def csrf_token(secure_client):
    def get_token(active_client=secure_client):
        html = active_client.get("/login").get_data(as_text=True)
        match = re.search(r'name="csrf-token" content="([^"]+)"', html)
        assert match, "login page did not render a CSRF token"
        return match.group(1)
    return get_token


@pytest.fixture
def login():
    def do(active_client, role="SUPER_ADMIN", user_id=1, username="superadmin"):
        now = time.time()
        with active_client.session_transaction() as sess:
            sess.update({"user_id": user_id, "username": username, "role": role,
                         "email": username + "@qspark.com", "full_name": "Test User",
                         "wallet_balance": 100.0, "session_created_at": now,
                         "last_activity_at": now})
    return do


@pytest.fixture
def auth_user():
    return {"user_id": 1, "username": "superadmin", "role": "SUPER_ADMIN",
            "account_status": "ACTIVE", "password_hash": PASSWORD_HASH,
            "wallet_balance": 100.0}


@pytest.fixture
def db_setting(fake_transport):
    def set_value(value):
        if value is None:
            fake_transport.set("GET", "api/system/super-admin/write-backend",
                               FakeResponse({"error": "not found", "code": 404}))
        else:
            fake_transport.set("GET", "api/system/super-admin/write-backend",
                               FakeResponse({"write_backend": value}))
    set_value("ORDS")
    return set_value


@pytest.fixture
def fake_clock(monkeypatch):
    import importlib
    oic = importlib.import_module("src.services.oic")
    clock = {"now": 1000.0}
    monkeypatch.setattr(oic, "_monotonic", lambda: clock["now"])
    return clock

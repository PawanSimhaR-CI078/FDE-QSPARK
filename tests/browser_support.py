"""Fake-ORDS live server shared by the Playwright suites.

The app is ORDS-backed, so browser tests cannot use a throwaway SQLite file.
This runs the real Flask app in a thread with ``requests`` replaced by a fake
ORDS transport. No real credentials, database or network service are touched.
"""

import os
import threading
import time
from contextlib import contextmanager
from urllib.parse import urlparse

import requests
from werkzeug.serving import make_server

from tests.conftest import FakeResponse, PASSWORD_HASH, TEST_PASSWORD

USERS = {
    "cust1": {
        "user_id": 2, "username": "cust1", "email": "cust1@qspark.com",
        "full_name": "Test Customer", "role": "CUSTOMER",
    },
    "admin1": {
        "user_id": 3, "username": "admin1", "email": "admin1@qspark.com",
        "full_name": "Test Admin", "role": "ADMIN",
    },
    "superadmin": {
        "user_id": 1, "username": "superadmin", "email": "superadmin@qspark.com",
        "full_name": "Test Super Admin", "role": "SUPER_ADMIN",
    },
}
LANDING = {
    "cust1": "/dashboard",
    "admin1": "/admin/dashboard",
    "superadmin": "/super-admin/dashboard",
}
# The 18 authenticated pages: customer, admin and super admin.
PAGES = {
    "cust1": ["/dashboard", "/booking", "/bookings/my", "/wallet", "/profile"],
    "admin1": ["/admin/dashboard", "/admin/bookings", "/admin/customers",
               "/admin/slots", "/admin/analytics", "/admin/master", "/admin/qr-scan"],
    "superadmin": ["/super-admin/dashboard", "/super-admin/admins",
                   "/super-admin/infrastructure", "/super-admin/analytics",
                   "/super-admin/system", "/super-admin/access"],
}


def _view(user):
    return {
        "user_id": user["user_id"], "username": user["username"],
        "email": user["email"], "full_name": user["full_name"],
        "role": user["role"], "account_status": "ACTIVE",
        "wallet_balance": 100.0,
        "password_hash": PASSWORD_HASH,
    }


class BrowserORDS:
    """Minimal ORDS envelope writer for the endpoints browser pages call."""

    def __init__(self):
        self.calls = []
        self.responses = {}

    def set(self, method, tail, response):
        self.responses[(method.upper(), tail)] = response

    def call(self, method, url, **kwargs):
        path = urlparse(url).path
        marker = "/qsparking/api/v3/"
        tail = path.split(marker, 1)[1] if marker in path else path
        self.calls.append((method.upper(), tail))
        return self._response(method.upper(), tail, kwargs)

    def _response(self, method, tail, kwargs):
        if (method, tail) in self.responses:
            return self.responses[(method, tail)]
        if tail == "api/auth/login" and method == "POST":
            body = kwargs.get("json") or kwargs.get("data") or {}
            name = str(body.get("username") or "").strip().lower()
            for user in USERS.values():
                if name in (user["username"], user["email"].lower()):
                    return FakeResponse(_view(user))
            return FakeResponse({"error": "Invalid username/email or password", "code": 401})
        if tail == "api/auth/me" and method == "GET":
            actor_id = (kwargs.get("params") or {}).get("actor_user_id")
            for user in USERS.values():
                if user["user_id"] == actor_id:
                    return FakeResponse(_view(user))
            return FakeResponse({"error": "Unknown actor", "code": 401})
        if tail == "api/system/status":
            return FakeResponse({"system_status": "ONLINE"})
        if tail == "api/system/page-access":
            return FakeResponse({"items": []})
        if tail == "api/system/super-admin/write-backend":
            return FakeResponse({"write_backend": "ORDS"})
        if tail == "api/system/super-admin/audit-log":
            return FakeResponse({"items": []})
        if tail == "api/slots/vehicle-types":
            return FakeResponse({"items": [{
                "vehicle_type_id": 1, "type_name": "Car",
                "hourly_rate": 20, "overstay_rate": 30, "is_active": 1,
            }]})
        if tail == "api/slots/floors":
            return FakeResponse({"items": [{
                "floor_id": 1, "floor_code": "F1", "floor_status": "OPEN",
                "available_slots": 4, "occupancy_percent": 0,
            }]})
        if tail == "api/slots/availability":
            return FakeResponse({"items": [{
                "slot_id": 1, "slot_number": "F1-01", "status": "AVAILABLE",
                "vehicle_type_id": 1, "vehicle_type": "Car", "floor_id": 1,
                "floor_code": "F1",
            }]})
        if tail == "api/bookings/my":
            return FakeResponse({"items": [{
                "booking_reference": "QS-SEED-1", "vehicle_number": "KA01AB1234",
                "floor_code": "F1", "slot_number": "F1-01", "vehicle_type": "Car",
                "booked_from": "2026-11-30T10:00:00", "booked_until": "2026-11-30T12:00:00",
                "booking_status": "CONFIRMED", "estimated_amount": 40.0, "has_entered": False,
            }]})
        if tail == "api/admin/bookings":
            return FakeResponse({"items": [{
                "booking_reference": "QS-SEED-2", "full_name": "Seed Customer",
                "username": "cust1", "vehicle_number": "KA01AB1234", "vehicle_type": "Car",
                "floor_code": "F1", "slot_number": "F1-02",
                "booked_from": "2026-11-30T10:00:00", "booked_until": "2026-11-30T12:00:00",
                "entry_time": None, "exit_time": None, "booking_status": "CONFIRMED",
                "estimated_amount": 40.0,
            }]})
        # Empty but shape-complete response for the remaining read endpoints.
        return FakeResponse({
            "code": 200, "items": [], "floors": [], "revenue_summary": [],
            "kpis": {}, "slots": [], "bookings": [], "transactions": [],
            "tables": [], "rules": [], "admins": [], "overview": [],
        })


@contextmanager
def live_server(port):
    """Start the real app on ``port`` with requests redirected to fake ORDS."""
    fake = BrowserORDS()
    methods = ("get", "post", "put", "patch", "delete")
    originals = {name: getattr(requests, name) for name in methods}
    env = {
        "APP_ENV": "development",
        "SECRET_KEY": "browser-test-secret",
        "WRITE_BACKEND": "ORDS",
        "ORDS_BASE_URL": "https://ords.test/ords/nov_2026_batch",
        "QSPARK_INTERNAL_TOKEN": "browser-test-token",
        "SESSION_TIMEOUT": "3600",
    }
    previous = {key: os.environ.get(key) for key in env}
    os.environ.update(env)
    for name in methods:
        setattr(requests, name,
                lambda url, _m=name.upper(), _f=fake, **kw: _f.call(_m, url, **kw))

    server = None
    thread = None
    try:
        from app import create_app
        app = create_app()
        server = make_server("127.0.0.1", port, app, threaded=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        time.sleep(0.4)
        yield f"http://127.0.0.1:{port}", fake
    finally:
        if server is not None:
            server.shutdown()
        if thread is not None:
            thread.join(timeout=5)
        for name, value in originals.items():
            setattr(requests, name, value)
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def sign_in(page, base_url, username):
    """Log in through the real form and wait for the role landing page."""
    page.goto(base_url + "/login")
    page.fill("#username", username)
    page.fill("#password", TEST_PASSWORD)
    page.click("#loginBtn")
    page.wait_for_url("**" + LANDING[username], timeout=15000)

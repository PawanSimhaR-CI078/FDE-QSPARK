import json

import pytest
import requests

from src.services import oic
from tests.conftest import FakeResponse, OIC_BASE, TEST_PASSWORD

PROJECT = "QSPARK_MANAGEMENT_SYSTEM"
BASE = f"{OIC_BASE}/ic/api/integration/v2/flows/rest/project/{PROJECT}"

# (Flask verb/path from ords.py, OIC verb, integration, OIC resource, sends body)
OPERATIONS = [
    ("POST", "api/auth/login", "POST", "QSPARK_AUTH_V1", "/auth/login", True),
    ("PATCH", "api/auth/me", "PATCH", "QSPARK_AUTH_V1", "/auth/me", True),
    ("POST", "api/bookings/hold", "POST", "QSPARK_BOOKING_WRITES_V1", "/bookings/hold", True),
    ("POST", "api/bookings/QSP-TEST/confirm", "POST", "QSPARK_BOOKING_WRITES_V1", "/bookings/QSP-TEST/confirm", False),
    ("POST", "api/bookings/QSP-TEST/cancel", "POST", "QSPARK_BOOKING_WRITES_V1", "/bookings/QSP-TEST/cancel", False),
    ("POST", "api/qr/scan", "POST", "QSPARK_BOOKING_WRITES_V1", "/qr/scan", True),
    ("POST", "api/admin/qr/scan", "POST", "QSPARK_BOOKING_WRITES_V1", "/admin/qr/scan", True),
    ("POST", "api/admin/users", "POST", "QSPARK_ADMIN_USERS_V1", "/admin/users", True),
    ("PUT", "api/admin/users/7", "PUT", "QSPARK_ADMIN_USERS_V1", "/admin/users/7", True),
    ("DELETE", "api/admin/users/7", "DELETE", "QSPARK_ADMIN_USERS_V1", "/admin/users/7", False),
    ("POST", "api/admin/users/7/wallet-adjustments", "POST", "QSPARK_ADMIN_USERS_V1", "/admin/users/7/wallet-adjustments", True),
    ("POST", "api/admin/slots/11/control-status", "PATCH", "QSPARK_ADMIN_CONFIG_V1", "/admin/slots/11/control-status", True),
    ("PUT", "api/admin/master/floors/3", "PUT", "QSPARK_ADMIN_CONFIG_V1", "/admin/master/floors/3", True),
    ("PUT", "api/admin/master/slots/11/status", "PUT", "QSPARK_ADMIN_CONFIG_V1", "/admin/master/slots/11/status", True),
    ("POST", "api/admin/cancellation-rules", "POST", "QSPARK_ADMIN_CONFIG_V1", "/admin/cancellation-rules", True),
    ("PUT", "api/admin/cancellation-rules/5", "PUT", "QSPARK_ADMIN_CONFIG_V1", "/admin/cancellation-rules/5", True),
    ("DELETE", "api/admin/cancellation-rules/5", "DELETE", "QSPARK_ADMIN_CONFIG_V1", "/admin/cancellation-rules/5", False),
    ("POST", "api/super-admin/admins", "POST", "QSPARK_SUPER_ADMIN_ADMINS_V1", "/super-admin/admins", True),
    ("PUT", "api/super-admin/admins/7", "PUT", "QSPARK_SUPER_ADMIN_ADMINS_V1", "/super-admin/admins/7", True),
    ("DELETE", "api/super-admin/admins/7", "DELETE", "QSPARK_SUPER_ADMIN_ADMINS_V1", "/super-admin/admins/7", False),
    ("POST", "api/super-admin/admins/7/status", "PATCH", "QSPARK_SUPER_ADMIN_ADMINS_V1", "/super-admin/admins/7/status", True),
    ("POST", "api/super-admin/users/7/wallet-adjustments", "POST", "QSPARK_SUPER_ADMIN_INFRA_V1", "/super-admin/users/7/wallet-adjustments", True),
    ("POST", "api/super-admin/floors", "POST", "QSPARK_SUPER_ADMIN_INFRA_V1", "/super-admin/floors", True),
    ("PUT", "api/super-admin/floors/3", "PUT", "QSPARK_SUPER_ADMIN_INFRA_V1", "/super-admin/floors/3", True),
    ("DELETE", "api/super-admin/floors/3", "DELETE", "QSPARK_SUPER_ADMIN_INFRA_V1", "/super-admin/floors/3", False),
    ("POST", "api/super-admin/floors/3/slots", "POST", "QSPARK_SUPER_ADMIN_INFRA_V1", "/super-admin/floors/3/slots", True),
    ("PUT", "api/super-admin/slots/11", "PUT", "QSPARK_SUPER_ADMIN_INFRA_V1", "/super-admin/slots/11", True),
    ("DELETE", "api/super-admin/slots/11", "DELETE", "QSPARK_SUPER_ADMIN_INFRA_V1", "/super-admin/slots/11", False),
    ("POST", "api/super-admin/bookings/QSP-TEST/cancel", "POST", "QSPARK_SUPER_ADMIN_INFRA_V1", "/super-admin/bookings/QSP-TEST/cancel", False),
    ("PATCH", "api/system/super-admin/session", "PATCH", "QSPARK_SUPER_ADMIN_INFRA_V1", "/system/super-admin/session", True),
    ("PATCH", "api/system/super-admin/system/status", "PATCH", "QSPARK_SUPER_ADMIN_INFRA_V1", "/system/super-admin/system/status", True),
]


@pytest.mark.parametrize("verb,path,oic_verb,integration,resource,has_body", OPERATIONS)
def test_operation_maps_to_expected_integration_verb_and_path(
        env, fake_transport, fake_clock, verb, path, oic_verb, integration, resource, has_body):
    kwargs = {"json": {"sample": True}} if has_body else {}
    status, _ = oic.call(verb, path, actor_user_id=7, actor_role="SUPER_ADMIN", **kwargs)

    assert status == 200
    calls = [c for c in fake_transport.calls if c["path"] != "/oauth2/token"]
    assert len(calls) == 1
    call = calls[0]
    assert call["method"] == oic_verb
    assert call["url"] == f"{BASE}/{integration}/1.0{resource}"
    assert call["tail"] == resource.lstrip("/")
    assert "{" not in call["url"]


@pytest.mark.parametrize("verb,path,_oic_verb,_integration,_resource,has_body", OPERATIONS)
def test_no_body_operations_send_neither_json_nor_content_type(
        env, fake_transport, fake_clock, verb, path, _oic_verb, _integration, _resource, has_body):
    kwargs = {"json": {"sample": True}} if has_body else {}
    oic.call(verb, path, actor_user_id=7, **kwargs)

    call = [c for c in fake_transport.calls if c["path"] != "/oauth2/token"][0]
    if has_body:
        assert call["json"] == {"sample": True}
        assert call["headers"].get("Content-Type") == "application/json"
    else:
        assert call["json"] is None
        assert "Content-Type" not in call["headers"]


def test_auth_actor_and_internal_headers_are_sent_but_role_is_not(env, fake_transport, fake_clock):
    oic.call("PATCH", "api/auth/me", json={"full_name": "X"},
             actor_user_id=7, actor_role="SUPER_ADMIN")

    call = [c for c in fake_transport.calls if c["path"] != "/oauth2/token"][0]
    assert call["headers"]["Authorization"] == "Bearer tok-1"
    assert call["headers"]["X-QSPARK-Actor-Id"] == "7"
    assert call["headers"]["X-QSPARK-Internal-Token"] == "internal-token"
    for key, value in call["headers"].items():
        requests.utils.check_header_validity((key, value))
    assert not any("role" in k.lower() for k in call["headers"])
    assert "actor_role" not in (call["params"] or {})
    assert "actor_role" not in (call["data"] or {})


def test_token_is_fetched_once_and_reused(env, fake_transport, fake_clock):
    oic.call("PATCH", "api/auth/me", json={"full_name": "A"})
    oic.call("PATCH", "api/auth/me", json={"full_name": "B"})

    tokens = fake_transport.calls_to("/oauth2/token")
    assert len(tokens) == 1
    assert tokens[0]["data"]["grant_type"] == "client_credentials"
    assert tokens[0]["data"]["scope"] == "qspark.write"
    assert len(fake_transport.calls) == 3


def test_token_uses_basic_client_auth_with_scope_in_body(env, fake_transport, fake_clock):
    oic.call("PATCH", "api/auth/me", json={"full_name": "A"})

    token = fake_transport.calls_to("/oauth2/token")[0]
    assert token["auth"] == ("client-id", "client-secret")
    assert token["data"] == {
        "grant_type": "client_credentials",
        "scope": "qspark.write",
    }


def test_token_is_refreshed_before_expiry(env, fake_transport, fake_clock):
    fake_transport.set("POST", "/oauth2/token", [
        FakeResponse({"access_token": "tok-1", "expires_in": 3600}),
        FakeResponse({"access_token": "tok-2", "expires_in": 3600}),
    ])
    oic.call("PATCH", "api/auth/me", json={"full_name": "A"})

    fake_clock["now"] = 1000 + 3600 - 60 + 1
    oic.call("PATCH", "api/auth/me", json={"full_name": "B"})

    assert len(fake_transport.calls_to("/oauth2/token")) == 2
    calls = [c for c in fake_transport.calls if c["path"] != "/oauth2/token"]
    assert [c["headers"]["Authorization"] for c in calls] == ["Bearer tok-1", "Bearer tok-2"]


def test_oic_401_clears_token_cache_and_retries_once(env, fake_transport, fake_clock):
    fake_transport.set("POST", "/oauth2/token", [
        FakeResponse({"access_token": "tok-1", "expires_in": 3600}),
        FakeResponse({"access_token": "tok-2", "expires_in": 3600}),
    ])
    fake_transport.set("PATCH", "auth/me", [
        FakeResponse({"error": "unauthorized"}, status_code=401),
        FakeResponse({"data": json.dumps({"ok": True})}),
    ])

    status, body = oic.call("PATCH", "api/auth/me", json={"full_name": "A"})

    assert (status, body) == (200, {"ok": True})
    assert len(fake_transport.calls_to("/oauth2/token")) == 2
    writes = [c for c in fake_transport.calls if c["path"] != "/oauth2/token"]
    assert len(writes) == 2
    assert writes[-1]["headers"]["Authorization"] == "Bearer tok-2"


def test_oic_401_does_not_retry_more_than_once(env, fake_transport, fake_clock):
    fake_transport.set("PATCH", "auth/me", FakeResponse({"error": "unauthorized"},
                                                        status_code=401))

    status, _ = oic.call("PATCH", "api/auth/me", json={"full_name": "A"})

    assert status == 401
    assert len([c for c in fake_transport.calls if c["path"] != "/oauth2/token"]) == 2


def test_data_envelope_is_unwrapped(env, fake_transport, fake_clock):
    fake_transport.set("PATCH", "auth/me",
                       FakeResponse({"data": json.dumps({"full_name": "Updated"})}))

    assert oic.call("PATCH", "api/auth/me", json={"full_name": "Updated"}) == \
           (200, {"full_name": "Updated"})


def test_missing_or_malformed_data_returns_502(env, fake_transport, fake_clock):
    for payload in ({"ok": True}, {"data": "{not json"}):
        fake_transport.set("PATCH", "auth/me", FakeResponse(payload))
        status, body = oic.call("PATCH", "api/auth/me", json={"full_name": "X"})
        assert status == 502
        assert body["code"] == 502


def test_business_code_in_data_is_returned_for_ords_response_mapping(
        env, fake_transport, fake_clock):
    fake_transport.set("PATCH", "auth/me",
                       FakeResponse({"data": json.dumps({"code": 403,
                                                         "error": "Forbidden"})}))

    status, body = oic.call("PATCH", "api/auth/me", json={"full_name": "X"})

    assert status == 200
    assert body["code"] == 403


def test_business_code_becomes_http_status_in_flask(client, login, env, db_setting,
                                                     fake_transport):
    login(client)
    env.setenv("WRITE_BACKEND", "OIC")
    fake_transport.set("PATCH", "auth/me",
                       FakeResponse({"data": json.dumps({"code": 403,
                                                         "error": "Forbidden"})}))

    result = client.patch("/api/auth/me", json={"full_name": "X"})

    assert result.status_code == 403
    assert result.get_json()["error"] == "Forbidden"


def test_unknown_path_fails_before_any_http(env, fake_transport, fake_clock):
    status, body = oic.call("POST", "api/unknown", json={})

    assert status == 502
    assert body["code"] == 502
    assert fake_transport.calls == []

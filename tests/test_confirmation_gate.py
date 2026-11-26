import logging

import pytest

from tests.conftest import FakeResponse, PASSWORD_HASH, TEST_PASSWORD

STATUS_PATH = "/api/system/super-admin/system/status"
BACKEND_PATH = "/api/system/super-admin/write-backend"
PATHS = [STATUS_PATH, BACKEND_PATH]


def body_for(path, target, **gate):
    key = "system_status" if path == STATUS_PATH else "write_backend"
    return {key: target, **gate}


def target_for(path):
    return "OFFLINE" if path == STATUS_PATH else "OIC"


def good_gate(target):
    return {"confirm_word": target, "password": TEST_PASSWORD}


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("gate", [
    {"password": TEST_PASSWORD},
    {"confirm_word": "WRONG", "password": TEST_PASSWORD},
])
def test_missing_or_wrong_confirm_word_is_rejected_without_backend_call(
        client, login, fake_transport, path, gate):
    login(client)

    result = client.patch(path, json=body_for(path, target_for(path), **gate))

    assert result.status_code == 403
    assert result.get_json() == {"error": "Confirmation failed", "code": 403}
    assert fake_transport.calls == []


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("case", ["wrong_password", "other_user", "wrong_role"])
def test_failed_reauthentication_is_rejected_without_action_backend_call(
        client, login, fake_transport, auth_user, path, case):
    login(client)
    target = target_for(path)
    if case == "other_user":
        fake_transport.set("POST", "api/auth/login",
                           FakeResponse(dict(auth_user, user_id=2)))
    elif case == "wrong_role":
        fake_transport.set("POST", "api/auth/login",
                           FakeResponse(dict(auth_user, role="ADMIN")))
    password = "wrong-password" if case == "wrong_password" else TEST_PASSWORD

    result = client.patch(path, json=body_for(path, target,
                                              confirm_word=target, password=password))

    assert result.status_code == 403
    assert result.get_json() == {"error": "Confirmation failed", "code": 403}
    assert not [c for c in fake_transport.write_calls()
                if c["tail"] in ("api/system/super-admin/system/status",
                                 "api/system/super-admin/write-backend")]


@pytest.mark.parametrize("path", PATHS)
def test_correct_confirmation_performs_the_intended_action(client, login, fake_transport, path):
    login(client)
    target = target_for(path)
    fake_transport.set("PATCH", "api/" + path.removeprefix("/api/"),
                       FakeResponse({("system_status" if path == STATUS_PATH
                                      else "write_backend"): target}))

    result = client.patch(path, json=body_for(path, target, **good_gate(target)))

    key = "system_status" if path == STATUS_PATH else "write_backend"
    assert result.status_code == 200
    assert result.get_json()[key] == target
    assert [c["tail"] for c in fake_transport.write_calls()
            if c["tail"].startswith("api/system/super-admin/")] == ["api/" + path.removeprefix("/api/")]


def test_status_write_forwards_only_the_business_field(client, login, fake_transport):
    login(client)
    target = "OFFLINE"
    fake_transport.set("PATCH", "api/system/super-admin/system/status",
                       FakeResponse({"system_status": target}))

    assert client.patch(STATUS_PATH, json=body_for(
        STATUS_PATH, target, **good_gate(target))).status_code == 200

    status_writes = [c for c in fake_transport.write_calls()
                     if c["tail"] == "api/system/super-admin/system/status"]
    assert len(status_writes) == 1
    forwarded = status_writes[0]["json"]
    assert forwarded == {"system_status": target}
    assert TEST_PASSWORD not in str(forwarded)
    assert "confirm_word" not in forwarded


def test_each_sensitive_action_needs_its_own_confirmation(client, login, fake_transport):
    login(client)
    fake_transport.set("PATCH", "api/system/super-admin/system/status",
                       FakeResponse({"system_status": "OFFLINE"}))
    fake_transport.set("PATCH", "api/system/super-admin/write-backend",
                       FakeResponse({"write_backend": "OIC"}))

    assert client.patch(STATUS_PATH, json=body_for(
        STATUS_PATH, "OFFLINE", **good_gate("OFFLINE"))).status_code == 200
    replay = client.patch(BACKEND_PATH, json=body_for(
        BACKEND_PATH, "OIC", confirm_word="OFFLINE", password=TEST_PASSWORD))
    assert replay.status_code == 403
    again = client.patch(STATUS_PATH, json={"system_status": "ONLINE"})
    assert again.status_code == 403

    assert [c["tail"] for c in fake_transport.write_calls()
            if c["tail"].startswith("api/system/super-admin/")] == [
        "api/system/super-admin/system/status"]


@pytest.mark.parametrize("path", PATHS)
def test_csrf_token_is_required_on_step_up_writes(secure_client, login, csrf_token, path):
    token = csrf_token()
    login(secure_client)
    target = target_for(path)
    body = body_for(path, target, **good_gate(target))

    assert secure_client.patch(path, json=body).status_code == 400
    assert secure_client.patch(path, json=body,
                               headers={"X-CSRFToken": token}).status_code == 200


def test_password_and_hash_are_not_exposed_in_response_session_or_logs(
        client, login, fake_transport, caplog):
    caplog.set_level(logging.DEBUG)
    login(client)

    result = client.patch(STATUS_PATH, json=body_for(
        STATUS_PATH, "OFFLINE", **good_gate("OFFLINE")))
    with client.session_transaction() as sess:
        session_text = repr(dict(sess))

    assert result.status_code == 200
    for secret in (TEST_PASSWORD, PASSWORD_HASH):
        assert secret not in result.get_data(as_text=True)
        assert secret not in session_text
        assert secret not in caplog.text


def test_oic_token_is_not_exposed_in_response_session_or_logs(
        client, login, env, db_setting, fake_transport, caplog):
    caplog.set_level(logging.DEBUG)
    env.setenv("WRITE_BACKEND", "OIC")
    login(client)

    result = client.patch("/api/auth/me", json={"full_name": "Updated"})
    with client.session_transaction() as sess:
        session_text = repr(dict(sess))

    assert result.status_code == 200
    assert "tok-1" not in result.get_data(as_text=True)
    assert "tok-1" not in session_text
    assert "tok-1" not in caplog.text

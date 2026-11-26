import json
from pathlib import Path

from tests.conftest import FakeResponse, TEST_PASSWORD

PROFILE_ROUTE = "/api/auth/me"
PROFILE_BODY = {"full_name": "New Name"}


def test_env_override_wins_over_database(client, login, db_setting, env, fake_transport):
    db_setting("ORDS")
    env.setenv("WRITE_BACKEND", "OIC")
    login(client)

    assert client.patch(PROFILE_ROUTE, json=PROFILE_BODY).status_code == 200

    assert [c["tail"] for c in fake_transport.calls_to("auth/me")] == ["auth/me"]
    assert not [c for c in fake_transport.write_calls()
                if c["tail"] == "api/auth/me"]


def test_missing_db_setting_fails_closed_to_ords(client, login, db_setting, fake_transport):
    db_setting(None)
    login(client)

    assert client.patch(PROFILE_ROUTE, json=PROFILE_BODY).status_code == 200

    assert [c["tail"] for c in fake_transport.write_calls()] == ["api/auth/me"]


def test_invalid_db_setting_fails_closed_to_ords(client, login, db_setting, fake_transport):
    db_setting("GARBAGE")
    login(client)

    assert client.patch(PROFILE_ROUTE, json=PROFILE_BODY).status_code == 200

    assert [c["tail"] for c in fake_transport.write_calls()] == ["api/auth/me"]


def test_db_resolution_uses_internal_token_for_service_read(client, login, db_setting,
                                                             fake_transport):
    login(client)

    assert client.patch(PROFILE_ROUTE, json=PROFILE_BODY).status_code == 200

    reads = [c for c in fake_transport.calls
             if c["tail"] == "api/system/super-admin/write-backend"]
    assert reads[0]["headers"]["X-QSPARK-Internal-Token"] == "internal-token"
    assert "internal-token" not in str(reads[0]["params"])


def test_backend_is_resolved_per_request(client, login, db_setting, fake_transport):
    login(client)

    db_setting("ORDS")
    assert client.patch(PROFILE_ROUTE, json=PROFILE_BODY).status_code == 200
    db_setting("OIC")
    assert client.patch(PROFILE_ROUTE, json=PROFILE_BODY).status_code == 200

    writes = [c for c in fake_transport.write_calls()
              if c["path"] != "/oauth2/token"]
    assert [c["tail"] for c in writes] == ["api/auth/me", "auth/me"]


def test_same_route_returns_same_response_in_both_modes(client, login, db_setting,
                                                        fake_transport):
    login(client)
    body = {"full_name": "Updated"}
    fake_transport.set("PATCH", "api/auth/me", FakeResponse(body))
    fake_transport.set("PATCH", "auth/me",
                       FakeResponse({"data": json.dumps(body)}))

    db_setting("ORDS")
    ords_result = client.patch(PROFILE_ROUTE, json=PROFILE_BODY)
    db_setting("OIC")
    oic_result = client.patch(PROFILE_ROUTE, json=PROFILE_BODY)

    assert (ords_result.status_code, ords_result.get_json()) == \
           (oic_result.status_code, oic_result.get_json())


def test_get_stays_on_ords_in_oic_mode(client, login, env, fake_transport):
    env.setenv("WRITE_BACKEND", "OIC")
    login(client)

    assert client.get("/api/system/status").status_code == 200

    assert [c["tail"] for c in fake_transport.calls] == ["api/system/status"]
    assert not fake_transport.write_calls()


def test_control_plane_writes_stay_on_ords_in_oic_mode(client, login, env, fake_transport):
    env.setenv("WRITE_BACKEND", "OIC")
    login(client)
    gate = {"confirm_word": "OIC", "password": TEST_PASSWORD}

    assert client.patch("/api/system/super-admin/write-backend",
                        json=dict(gate, write_backend="OIC")).status_code == 200
    assert client.patch("/api/system/super-admin/system/status",
                        json=dict(gate, system_status="OFFLINE",
                                  confirm_word="OFFLINE")).status_code == 200

    tails = [c["tail"] for c in fake_transport.write_calls()
             if c["tail"] not in ("api/auth/login",)]
    assert tails == ["api/system/super-admin/write-backend",
                     "api/system/super-admin/system/status"]


def test_ords_script_binds_internal_token_header():
    source = (Path(__file__).resolve().parents[1] /
              "oracle/11_write_backend_setting.sql").read_text(encoding="utf-8")

    assert "ORDS.DEFINE_PARAMETER" in source
    assert "p_name               => 'X-QSPARK-Internal-Token'" in source
    assert "v_in  VARCHAR2(200) := :internal_token;" in source

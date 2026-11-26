import json
from pathlib import Path

from tests.conftest import FakeResponse

AUDIT_ROUTE = "/api/system/super-admin/audit-log"


def test_super_admin_can_read_audit_log(client, login, fake_transport):
    fake_transport.set(
        "GET", "api/system/super-admin/audit-log",
        FakeResponse({"items": [{"action_type": "SYSTEM_ONLINE"}]}))
    login(client)

    result = client.get(AUDIT_ROUTE)

    assert result.status_code == 200
    assert result.get_json()["items"][0]["action_type"] == "SYSTEM_ONLINE"
    call = fake_transport.calls_to("api/system/super-admin/audit-log")[0]
    assert call["params"]["actor_user_id"] == 1
    assert call["params"]["actor_role"] == "SUPER_ADMIN"


def test_customer_cannot_read_audit_log(client, login):
    login(client, role="CUSTOMER")

    assert client.get(AUDIT_ROUTE).status_code == 403


def test_audit_read_is_wired_in_sql_and_page():
    root = Path(__file__).resolve().parents[1]
    sql = (root / "oracle/12_audit_log.sql").read_text(encoding="utf-8")
    page = (root / "src/templates/super_admin_system.html").read_text(encoding="utf-8")

    assert "api/system/super-admin/audit-log" in sql
    assert "'SUPER_ADMIN'" in sql
    assert "QS.get('/api/system/super-admin/audit-log')" in page
    assert "'actor'       VALUE u.username) RETURNING CLOB" in sql

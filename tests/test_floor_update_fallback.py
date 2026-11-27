"""Super Admin floor status writes use the working master alias."""

from tests.conftest import FakeResponse


def test_floor_update_uses_master_alias(client, fake_transport, login):
    login(client)
    fake_transport.set("PUT", "api/admin/master/floors/1",
                       FakeResponse({"message": "Floor updated"}))

    resp = client.put("/api/super-admin/floors/1", json={"floor_status": "OPEN"})

    assert resp.status_code == 200
    assert resp.get_json() == {"message": "Floor updated"}
    assert [c["tail"] for c in fake_transport.calls_to("api/admin/master/floors/1")] == [
        "api/admin/master/floors/1"]
    assert fake_transport.calls_to("api/super-admin/floors/1") == []

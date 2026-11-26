import pytest

ROUTES = [
    ("GET", "/api/system/super-admin/session"),
    ("PATCH", "/api/system/super-admin/session"),
    ("PATCH", "/api/system/super-admin/system/status"),
    ("GET", "/api/system/super-admin/write-backend"),
    ("PATCH", "/api/system/super-admin/write-backend"),
    ("GET", "/api/system/page-access"),
    ("PATCH", "/api/system/page-access"),
]


@pytest.mark.parametrize("verb,path", ROUTES)
def test_super_admin_route_rejects_anonymous(client, fake_transport, verb, path):
    result = client.open(path, method=verb, json={})

    assert result.status_code == 401
    assert result.get_json()["error"] == "Authentication required"
    assert fake_transport.calls == []


@pytest.mark.parametrize("verb,path", ROUTES)
@pytest.mark.parametrize("role", ["ADMIN", "CUSTOMER"])
def test_super_admin_route_rejects_other_roles(client, login, fake_transport,
                                                verb, path, role):
    login(client, role=role, user_id=2, username="other")

    result = client.open(path, method=verb, json={})

    assert result.status_code == 403
    assert result.get_json()["error"] == "Role privileges required"
    assert fake_transport.calls == []

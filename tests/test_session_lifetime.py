"""Session lifetime follows the configured SESSION_TIMEOUT value."""

import time

import pytest


@pytest.mark.parametrize("age_minutes, expected_status", [
    (25, 200),
    (31, 302),
])
def test_effective_session_cap_uses_configured_timeout(
    app, client, login, monkeypatch, age_minutes, expected_status
):
    app.config["SESSION_TIMEOUT"] = 30 * 60
    now = 1_000_000.0
    monkeypatch.setattr(time, "time", lambda: now)
    login(client)
    with client.session_transaction() as sess:
        sess["session_created_at"] = now - age_minutes * 60
        sess["last_activity_at"] = now

    assert client.get("/dashboard").status_code == expected_status

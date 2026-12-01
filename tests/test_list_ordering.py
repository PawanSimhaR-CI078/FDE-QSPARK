"""Time-ordered lists are newest-first at the shared ORDS response boundary."""

from tests.conftest import FakeResponse

REF = "QSP-20261128-093012345678-ABCDEF12"


def test_my_bookings_put_latest_booking_or_scan_first(client, fake_transport, login):
    fake_transport.set("GET", "api/bookings/my", FakeResponse({"items": [
        {"booking_reference": "OLD", "booked_from": "2026-11-20T09:00:00"},
        {"booking_reference": "NEW", "booked_from": "2026-11-28T09:00:00"},
        {"booking_reference": "SCANNED", "booked_from": "2026-11-21T09:00:00",
         "entry_time": "2026-11-29T08:15:00"},
    ]}))
    login(client, role="CUSTOMER", user_id=2)

    items = client.get("/api/bookings/my").get_json()["items"]
    assert [b["booking_reference"] for b in items] == ["SCANNED", "NEW", "OLD"]


def test_booking_events_are_newest_first(client, fake_transport, login):
    fake_transport.set("GET", f"api/bookings/{REF}", FakeResponse({
        "booking_reference": REF, "user_id": 2, "events": [
            {"event_type": "ENTRY", "created_at": "2026-11-28T09:00:00"},
            {"event_type": "EXIT", "created_at": "2026-11-28T11:30:00"},
        ]}))
    login(client, role="CUSTOMER", user_id=2)

    events = client.get(f"/api/bookings/{REF}").get_json()["events"]
    assert [e["event_type"] for e in events] == ["EXIT", "ENTRY"]


def test_admin_bookings_are_newest_first(client, fake_transport, login):
    fake_transport.set("GET", "api/admin/bookings", FakeResponse({"items": [
        {"booking_reference": "OLD", "booked_from": "2026-11-01T09:00:00"},
        {"booking_reference": "NEW", "booked_from": "2026-11-28T09:00:00"},
    ]}))
    login(client)

    items = client.get("/api/admin/bookings").get_json()["items"]
    assert [b["booking_reference"] for b in items] == ["NEW", "OLD"]


def test_other_timestamped_lists_are_newest_first_too(client, fake_transport, login):
    fake_transport.set("GET", "api/system/super-admin/audit-log", FakeResponse({"items": [
        {"action_type": "OLD", "created_at": "2026-11-01T09:00:00"},
        {"action_type": "NEW", "created_at": "2026-11-28T09:00:00"},
    ]}))
    login(client)

    items = client.get("/api/system/super-admin/audit-log").get_json()["items"]
    assert [row["action_type"] for row in items] == ["NEW", "OLD"]


def test_floor_lists_use_business_hierarchy(client, fake_transport, login):
    payload = {"items": [
        {"floor_code": "B3"}, {"floor_code": "B1"}, {"floor_code": "OICF1"},
        {"floor_code": "B4"}, {"floor_code": "B2"}, {"floor_code": "OICF2"},
    ]}
    for tail in ("api/admin/floors", "api/admin/master/floors", "api/slots/floors"):
        fake_transport.set("GET", tail, FakeResponse(payload))
    login(client)

    expected = ["B1", "B2", "B3", "B4", "OICF1", "OICF2"]
    for path in ("/api/admin/floors", "/api/admin/master/floors", "/api/slots/floors"):
        items = client.get(path).get_json()["items"]
        assert [row["floor_code"] for row in items] == expected, path


def test_cancellation_rules_put_active_before_inactive_then_rule_code(client, fake_transport, login):
    fake_transport.set("GET", "api/admin/cancellation-rules", FakeResponse({"items": [
        {"rule_code": "R3", "is_active": 0},
        {"rule_code": "R1", "is_active": 1},
        {"rule_code": "R2", "is_active": 1},
    ]}))
    login(client)

    items = client.get("/api/admin/cancellation-rules").get_json()["items"]
    assert [row["rule_code"] for row in items] == ["R1", "R2", "R3"]


def test_customers_rank_status_before_recency(client, fake_transport, login):
    fake_transport.set("GET", "api/admin/users", FakeResponse({"items": [
        {"full_name": "Deleted newest", "account_status": "DELETED",
         "created_at": "2026-11-29T09:00:00"},
        {"full_name": "Pending old", "account_status": "PENDING",
         "created_at": "2026-11-02T09:00:00"},
        {"full_name": "Active old", "account_status": "ACTIVE",
         "created_at": "2026-11-03T09:00:00"},
        {"full_name": "Blocked new", "account_status": "BLOCKED",
         "created_at": "2026-11-28T09:00:00"},
        {"full_name": "Active new", "account_status": "ACTIVE",
         "created_at": "2026-11-30T09:00:00"},
    ]}))
    login(client)

    items = client.get("/api/admin/users").get_json()["items"]
    assert [row["full_name"] for row in items] == [
        "Active new", "Active old", "Blocked new", "Pending old", "Deleted newest"]

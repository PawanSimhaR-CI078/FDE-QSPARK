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

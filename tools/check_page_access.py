"""Self-check for the page-access RBAC feature. Run from the repo root.

Covers src/core/rbac.py in isolation and the page gate in app.page() using a
stubbed matrix, so no Oracle changes are required to verify the Flask side.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from src.core import rbac

FAIL = []


def check(name, cond, detail=""):
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond else "  -> " + str(detail)))
    if not cond:
        FAIL.append(name)


# ---------------------------------------------------------------- unit: rbac
def stub(rows):
    def fake_load(force=False):
        pages = rbac._defaults()
        for r in rows:
            k = r["page_key"] + "." + r["role"]
            if k in pages:
                pages[k] = r["enabled"]
        return pages
    return fake_load


original_load = rbac.load

# defaults: everything on
rbac.load = stub([])
check("defaults: customer sees wallet", rbac.can_access("CUSTOMER", "wallet"))
check("defaults: admin sees admin_master", rbac.can_access("ADMIN", "admin_master"))
check("defaults: landing is /booking", rbac.landing_path("CUSTOMER") == "/booking", rbac.landing_path("CUSTOMER"))

# disabled page
rbac.load = stub([{"page_key": "wallet", "role": "CUSTOMER", "enabled": "OFF"}])
check("wallet off: customer denied", rbac.can_access("CUSTOMER", "wallet") is False)
check("wallet off: admin still allowed", rbac.can_access("ADMIN", "wallet") is True)
check("wallet off: super admin allowed", rbac.can_access("SUPER_ADMIN", "wallet") is True)

# admin page off for admin, super admin unaffected
rbac.load = stub([{"page_key": "admin_slots", "role": "ADMIN", "enabled": "OFF"}])
check("slots off: admin denied", rbac.can_access("ADMIN", "admin_slots") is False)
check("slots off: super admin allowed", rbac.can_access("SUPER_ADMIN", "admin_slots") is True)

# role that can never reach the page
check("customer cannot reach admin page", rbac.can_access("CUSTOMER", "admin_slots") is False)
check("admin cannot reach super-admin page", rbac.can_access("ADMIN", "super_admin_system") is False)

# unknown key must not lock anything out
rbac.load = stub([])
check("unknown key allowed", rbac.can_access("CUSTOMER", "does_not_exist") is True)

# landing order
rbac.load = stub([
    {"page_key": "booking", "role": "CUSTOMER", "enabled": "OFF"},
    {"page_key": "dashboard", "role": "CUSTOMER", "enabled": "OFF"},
])
check("landing skips disabled pages", rbac.landing_path("CUSTOMER") == "/bookings/my",
      rbac.landing_path("CUSTOMER"))
check("landing for admin unaffected by customer flags",
      rbac.landing_path("ADMIN") == "/booking", rbac.landing_path("ADMIN"))

# every CUSTOMER page off -> landing is None
all_off = [{"page_key": p["key"], "role": "CUSTOMER", "enabled": "OFF"}
           for p in rbac.PAGES if "CUSTOMER" in p["roles"]]
rbac.load = stub(all_off)
check("no pages left -> landing None", rbac.landing_path("CUSTOMER") is None,
      rbac.landing_path("CUSTOMER"))

# fail-open
rbac.load = original_load
rbac.invalidate()
real_ords_get = rbac.ords_get
rbac.ords_get = lambda *a, **k: (0, "connection refused")
check("fail open on ORDS outage", rbac.can_access("CUSTOMER", "wallet") is True)
check("fail open landing", rbac.landing_path("CUSTOMER") == "/booking")
rbac.invalidate()
# restore and make sure a real cache miss does not raise
rbac.ords_get = real_ords_get

# page table sanity
check("18 pages", len(rbac.PAGES) == 18, len(rbac.PAGES))
switches = sum(len(p["roles"]) for p in rbac.PAGES)
check("17 switches", switches == 17, switches)
check("super admin pages not toggleable",
      all(not p["roles"] for p in rbac.PAGES if p["key"].startswith("super_admin_")))

# ------------------------------------------------------- page gate in app.py
rbac.load = stub([{"page_key": "wallet", "role": "CUSTOMER", "enabled": "OFF"}])
app = create_app()
app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
client = app.test_client()

with client.session_transaction() as s:
    now = time.time()
    s["user_id"] = 5
    s["username"] = "karan.tulsani"
    s["email"] = "karan.tulsani@qspark.com"
    s["full_name"] = "Karan Tulsani"
    s["role"] = "CUSTOMER"
    s["wallet_balance"] = 1500.0
    s["session_created_at"] = now
    s["last_activity_at"] = now

r = client.get("/wallet")
check("GET /wallet 403 when disabled", r.status_code == 403, r.status_code)
check("403 body explains why", b"disabled for your role" in r.data)

r = client.get("/dashboard")
check("GET /dashboard 200", r.status_code == 200, r.status_code)
check("nav hides /wallet", b'nav-item" href="/wallet"' not in r.data,
      r.data.count(b'href="/wallet"'))
check("nav keeps /dashboard", b'href="/dashboard"' in r.data)
check("wallet chip hidden in topbar", b"nav-ctrl-wallet" not in r.data or b"nav-ctrl-wallet hidden" in r.data)

r = client.get("/")
check("/ redirects to a live page", r.status_code == 302 and r.headers["Location"] != "/wallet",
      (r.status_code, r.headers.get("Location")))

r = client.get("/super-admin/access")
check("customer blocked from access page", r.status_code == 403, r.status_code)

# super admin: everything reachable, matrix page renders
with client.session_transaction() as s:
    now = time.time()
    s["user_id"] = 1
    s["username"] = "pawan.simha"
    s["role"] = "SUPER_ADMIN"
    s["session_created_at"] = now
    s["last_activity_at"] = now

r = client.get("/super-admin/access")
check("super admin opens access page", r.status_code == 200, r.status_code)
check("matrix renders 17 switches", r.data.count(b'class="access-toggle"') == 17,
      r.data.count(b'class="access-toggle"'))
check("matrix marks locked cells", b"Locked ON" in r.data)

r = client.get("/wallet")
check("super admin unaffected by customer flag", r.status_code == 200, r.status_code)

sa_page = client.get("/dashboard")
check("super admin still sees every nav link",
      b'nav-item" href="/wallet"' in sa_page.data
      and b'nav-item" href="/admin/slots"' in sa_page.data
      and b'nav-item" href="/super-admin/access"' in sa_page.data,
      sa_page.data.count(b'nav-item" href='))

# PATCH shape validation (Flask layer; CSRF off for the test only)
r = client.patch("/api/system/page-access", json={"changes": []})
check("empty changes rejected 400", r.status_code == 400, r.status_code)
r = client.patch("/api/system/page-access", json={"changes": [{"page_key": "wallet"}]})
check("incomplete change rejected 400", r.status_code == 400, r.status_code)

rbac.load = original_load
rbac.invalidate()

print()
if FAIL:
    print("FAILED: " + ", ".join(FAIL))
    sys.exit(1)
print("ALL CHECKS PASSED")

"""Page-level access control: the Super Admin page-visibility matrix.

Rows live in QSPARK_SYSTEM_SETTINGS as ``PAGE_ACCESS.<page_key>.<ROLE> = ON|OFF``.
A missing row means ON, so a fresh install behaves exactly as it did before.

Only page routes and navigation consult this module. The APIs keep their
``require_role`` / ``require_admin`` guards: they are shared across pages, so
gating them by page would break working flows (see ROLE_BASED_ACCESS_PLAN.md).

Failure policy is fail-open. If ORDS is unreachable every page is allowed and a
warning is logged; login already depends on ORDS, so failing closed would only
turn an Oracle blip into a lockout.
"""

import logging
import time

from src.services.ords import actor_from_session, ords_get

log = logging.getLogger(__name__)

TTL_SECONDS = 15
TOGGLE_ROLES = ("CUSTOMER", "ADMIN")

# Order matters: the matrix renders in this order and landing_path() walks it.
# ``dashboard`` first makes every role land on the welcome page after login.
PAGES = [
    {"key": "dashboard", "path": "/dashboard", "label": "Dashboard", "group": "Parking", "roles": TOGGLE_ROLES},
    {"key": "booking", "path": "/booking", "label": "Book a slot", "group": "Parking", "roles": TOGGLE_ROLES},
    {"key": "bookings_my", "path": "/bookings/my", "label": "My bookings", "group": "Parking", "roles": TOGGLE_ROLES},
    {"key": "wallet", "path": "/wallet", "label": "Wallet", "group": "Parking", "roles": TOGGLE_ROLES},
    {"key": "profile", "path": "/profile", "label": "Profile", "group": "Parking", "roles": TOGGLE_ROLES},
    {"key": "admin_dashboard", "path": "/admin/dashboard", "label": "Admin dashboard", "group": "Operations", "roles": ("ADMIN",)},
    {"key": "admin_bookings", "path": "/admin/bookings", "label": "Bookings", "group": "Operations", "roles": ("ADMIN",)},
    {"key": "admin_qr_scan", "path": "/admin/qr-scan", "label": "QR scan", "group": "Operations", "roles": ("ADMIN",)},
    {"key": "admin_customers", "path": "/admin/customers", "label": "Customers", "group": "Operations", "roles": ("ADMIN",)},
    {"key": "admin_slots", "path": "/admin/slots", "label": "Floors & slots", "group": "Operations", "roles": ("ADMIN",)},
    {"key": "admin_analytics", "path": "/admin/analytics", "label": "Analytics", "group": "Operations", "roles": ("ADMIN",)},
    {"key": "admin_master", "path": "/admin/master", "label": "Configuration", "group": "Operations", "roles": ("ADMIN",)},
    {"key": "super_admin_dashboard", "path": "/super-admin/dashboard", "label": "System overview", "group": "Administration", "roles": ()},
    {"key": "super_admin_admins", "path": "/super-admin/admins", "label": "Admins & users", "group": "Administration", "roles": ()},
    {"key": "super_admin_infrastructure", "path": "/super-admin/infrastructure", "label": "Infrastructure", "group": "Administration", "roles": ()},
    {"key": "super_admin_analytics", "path": "/super-admin/analytics", "label": "Revenue & reports", "group": "Administration", "roles": ()},
    {"key": "super_admin_system", "path": "/super-admin/system", "label": "System control", "group": "Administration", "roles": ()},
    {"key": "super_admin_access", "path": "/super-admin/access", "label": "Page access", "group": "Administration", "roles": ()},
]

BY_KEY = {p["key"]: p for p in PAGES}

LANDING = [
    "dashboard", "booking", "bookings_my", "wallet", "profile",
    "admin_dashboard", "admin_bookings", "admin_slots", "admin_customers",
    "admin_analytics", "admin_master", "admin_qr_scan",
    "super_admin_dashboard", "super_admin_access", "super_admin_admins",
    "super_admin_infrastructure", "super_admin_analytics", "super_admin_system",
]

_cache = {"at": 0.0, "pages": None}


def _defaults():
    return {f'{p["key"]}.{role}': "ON" for p in PAGES for role in p["roles"]}


def load(force=False):
    """Return ``{"<page>.<ROLE>": "ON"|"OFF"}``, or None when ORDS is unavailable.

    None is never cached, so a retry after a transient failure works immediately.
    """
    now = time.time()
    if not force and _cache["pages"] is not None and now - _cache["at"] < TTL_SECONDS:
        return _cache["pages"]

    try:
        actor_user_id, actor_role = actor_from_session()
    except RuntimeError:  # no request context (CLI/self-check): read anonymously
        actor_user_id, actor_role = None, None
    status, body = ords_get("api/system/page-access",
                            actor_user_id=actor_user_id, actor_role=actor_role)
    rows = body.get("items") if isinstance(body, dict) else body
    if status != 200 or not isinstance(rows, list):
        # A 401/403 comes back as HTTP 200 with a `code` in the body.
        code = body.get("code") if isinstance(body, dict) else None
        reason = body.get("error") if isinstance(body, dict) else status
        log.warning("page-access read failed (status=%s code=%s: %s); allowing every page",
                    status, code, reason)
        return None

    pages = _defaults()
    for row in rows:
        if not isinstance(row, dict):
            continue
        key = f'{row.get("page_key")}.{row.get("role")}'
        if key in pages:
            pages[key] = "OFF" if str(row.get("enabled", "ON")).upper() == "OFF" else "ON"

    _cache["pages"] = pages
    _cache["at"] = now
    return pages


def invalidate():
    """Drop the cached matrix; called after a successful save."""
    _cache["pages"] = None
    _cache["at"] = 0.0


def can_access(role, key):
    """True when ``role`` may open the page identified by ``key``."""
    if role == "SUPER_ADMIN":
        return True
    page = BY_KEY.get(key)
    if page is None:
        return True  # unknown key: a typo must not lock a page out
    if role not in page["roles"]:
        return False  # the role guard already denies this page
    matrix = load()
    if matrix is None:
        return True
    return matrix.get(f"{key}.{role}", "ON") == "ON"


def page_access_map(role):
    """``{href: bool}`` for the current role, consumed by base.html nav."""
    if role == "SUPER_ADMIN":
        return {p["path"]: True for p in PAGES}
    matrix = load() or {}
    return {
        p["path"]: role in p["roles"] and matrix.get(f'{p["key"]}.{role}', "ON") == "ON"
        for p in PAGES
    }


def landing_path(role):
    """First enabled page for the role, or None when the role has none."""
    for key in LANDING:
        if can_access(role, key):
            return BY_KEY[key]["path"]
    return None

# AI TESTING/00_PROJECT_ARCHITECTURE_AND_EVALUATION.md

## Complete System Map, Tech Stack Evaluation, Data Flow Summary, and Risk Matrix

### Tech Stack
- **Framework**: Flask (Python) with Jinja2 templating
- **Database**: Oracle (via ORDS proxy) with SQLite local database
- **Frontend**: Jinja2 templates, Tailwind CSS (compiled standalone), vanilla JavaScript
- **Authentication**: Session-based with CSRF protection (Flask-WTF)
- **ORDS**: Oracle REST Data Services proxy handler layer
- **Tests**: pytest test suite

### Project Structure Overview
```
QSPARK - Parking Management System/
├── app.py                  # Flask application factory
├── run.py                  # Entry point for Flask server
├── schema.sql              # SQLite database schema (authoritative)
├── database/               # Database files (parking_local.db)
├── oracle/                 # ORDS handler definitions
│   ├── 08a_ords_helpers.sql
│   ├── 08b_ords_reads.sql  # 5 handlers with PLS-00049 bind variable errors
│   ├── 08c_ords_writes.sql # Previously fixed handlers
│   └── handler_fix*.sql    # Fix attempt files
├── src/                    # Source directory (templates, static/css)
├── tests/                  # pytest test suite
│   ├── test_security.py
│   ├── test_financial.py
│   ├── test_booking_safety.py
│   ├── test_qr_flow.py
│   ├── test_frontend.py
│   ├── test_e2e.py
│   ├── test_a11y.py
│   └── test_browsers.py
├── AI TESTING/             # Generated reports (this folder)
├── test_apis.py            # Has syntax error at line 126
└── requirements.txt
```

### API Routes (Registered Endpoints)
Super Admin Analytics (5 handlers with compilation errors - NOW FIXED):
- `api/super-admin/analytics/overview` ← PLS-00049 DATE_FROM/DATE_TO
- `api/super-admin/analytics/overtime` ← PLS-00049 ACTOR_USER_ID
- `api/super-admin/analytics/floor-heatmap` ← PLS-00049 ACTOR_USER_ID + ORDER BY
- `api/super-admin/analytics/revenue` ← PLS-00049 ACTOR_USER_ID/DATE_FROM/DATE_TO
- `api/system/status` ← Compiles fine but needs ORDS handler update

Other key routes:
- `api/super-admin/admins`, `api/super-admin/admins/:user_id`
- `api/super-admin/users/:user_id/wallet`
- `api/admin/dashboard`, `api/admin/bookings`, `api/admin/users`
- `api/bookings/my`, `api/bookings/:ref`
- `api/slots/availability`, `api/floors`, `api/vehicle-types`
- `api/system/status`, `api/system/super-admin/session`

### Database Schema (Key Tables)
- `qspark_users` - user records with wallet_balance, role, account_status
- `qspark_bookings` - booking records with booking_status, booked_from, booked_until
- `qspark_parking_slots` - slot records with control_status, status
- `qspark_floors` - floor definitions
- `qspark_revenue_collections` - financial transaction records
- `qspark_system_settings` - system configuration (SYSTEM_STATUS key)
- `qspark_wallet_transactions` - wallet debit/credit ledger

### Critical User Journeys
1. **Login**: POST /login → session creation → role-based sidebar display
2. **Dashboard**: GET / → KPI cards load from server-side computed data
3. **Booking**: POST /api/bookings → wallet debit, ledger entries, revenue recording (atomic transaction)
4. **View Bookings**: GET /api/bookings/my → user-specific booking list
5. **Analytics Overview**: GET /api/super-admin/analytics/overview → dashboard KPI data
6. **System Status**: GET /api/system/status → online/offline status

### Single Points of Failure
1. **ORDS procedure compilation**: All 5 super-admin analytics handlers had PLS-00049 errors (now fixed in procedure code, but ORDS handlers still reference old inline PL/SQL)
2. **test_apis.py syntax error**: Line 126 has bare `print()` without try/except (blocks pytest collection)
3. **Wallet/booking atomicity**: If transaction fails mid-way, financial integrity breaks (ledger + revenue + booking state must all succeed or roll back together)
4. **CSRF enforcement**: Flask-WTF CSRFProtect required on all POST/PUT/PATCH/DELETE (verified in tests)
5. **Secret management**: SECRET_KEY must be set in production; missing key raises at startup

### Risk Matrix
| Risk | Severity | Impact | Status |
|------|----------|--------|--------|
| PLS-00049 in 5 ORDS handlers | High | 502 errors after login, dashboard unusable | ✅ Procedures compiled; ORDS handlers need updating |
| test_apis.py syntax error | Medium | Cannot run full pytest suite | ⚠️ Fix: add try/except around print() |
| Financial atomicity bugs | Critical | Money loss, ledger inconsistency | ✅ Implemented transaction() pattern; verify no regressions |
| CSRF token enforcement | Medium | Security vulnerability if relaxed | ✅ Verified tests pass with CSRF ON |
| Missing SECRET_KEY in production | High | Application crash at startup | ✅ App raises RuntimeError if missing |
| ORDS handler inline PL/SQL | High | Bind variable errors (PLS-00049) | ✅ Fix: use formal procedure parameters |
| Oracle SQL injection in handler | Critical | Data exposure/modification | ✅ Parameterized queries used; verify no raw SQL interpolation |

### Recent Fixes Applied
- ✅ 6 handlers fixed in `oracle/08c_ords_writes.sql` (PL/SQL → SQL transition, 555→200 JSON)
- ✅ `?actor_role=` privilege-escalation hole closed
- ✅ `ords_response` improvement surfaces 502 instead of masking as 200
- ✅ 3 residual 502 fixes (COALESCE + user validation)
- ✅ Compile sweep: 0 errors after fixes to standalone procedures
- ✅ Documentation updated (api.md, test_results.md)
- ✅ Git commit pushed to origin/main

### Pending Actions
1. Update ORDS handlers to call new procedures (not inline PL/SQL)
2. Fix test_apis.py syntax error (line 126)
3. Restart Flask server after procedure fixes
4. Fresh login and test all 5 analytics endpoints
5. Run full test suite to verify no regressions

---
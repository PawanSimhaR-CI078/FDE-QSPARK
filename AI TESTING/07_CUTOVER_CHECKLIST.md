# AI TESTING/07_CUTOVER_CHECKLIST.md

## Complete, Submission-Ready Production Cutover Runbook

### Pre-Cutover Freeze & Environment Variable Checklist

#### Environment Variable Checklist (Complete Before Freeze)
- [ ] `APP_ENV=production` set (or confirm development mode)
- [ ] `SECRET_KEY` set to strong, random value (NOT `dev-secret-key-not-for-production`)
  - **Why**: `app.py` raises `RuntimeError` if `APP_ENV=production` without `SECRET_KEY`
- [ ] `SESSION_COOKIE_SECURE=1` for HTTPS-only production (set to `0` for HTTP development)
- [ ] `SESSION_TIMEOUT` set appropriate value (default 3600 seconds = 1 hour)
- [ ] `MAX_CONTENT_LENGTH` set (default 1 MiB = 1048576 bytes; 413 on exceed)
- [ ] `WTF_CSRF_SSL_STRICT=true` when `APP_ENV=production`
- [ ] `WTF_CSRF_TIME_LIMIT=None` (CSRF tokens valid for whole session)
- [ ] `SESSION_COOKIE_HTTPONLY=true` (always)
- [ ] `SESSION_COOKIE_SAMESITE=Lax` (default; `Strict` for production-only)
- [ ] `DATABASE_PATH` points to correct production database location
- [ ] Verify no hardcoded secrets in source code or templates
- [ ] All `.env` variables documented in `.env.example` (if not, document manually)

#### Code Freeze Announcement
- **Date/Time**: T-Minus 24 hours before cutover
- **Action**: No new code deployments, no configuration changes, no database schema changes
- **Communication**: Notify all development teams; freeze branch merged to main only with emergency fixes
- **Owner**: Release Engineering Lead

#### Backup Verification
- [ ] Full database backup of `parking_local.db` completed
- [ ] Backup file size verified (> 0 bytes; not corrupted)
- [ ] Backup restoration tested in staging environment
- [ ] Compare row counts between backup and production: 
  - `qspark_users`: match
  - `qspark_bookings`: match
  - `qspark_revenue_collections`: match
- [ ] Backup checksum (SHA256) recorded and stored off-server
- [ ] **Owner**: DBA/DevOps
- **Why**: If data loss occurs during cutover, must have proven recoverable backup

### Database Backup & Migration Steps

#### Step 1: Pre-Deployment Backup
```bash
# In production directory
cp database/parking_local.db database/parking_local.db.backup.$(date +%Y%m%d_%H%M%S)
# Verify
ls -la database/parking_local.db.backup.*
sqlite3 database/parking_local.db.backup.* "SELECT COUNT(*) FROM qspark_users;"
sqlite3 database/parking_local.db.backup.* "SELECT COUNT(*) FROM qspark_bookings;"
```

#### Step 2: Oracle ORDS Procedure Compilation Verification
```sql
-- In SQL*Plus/SQL Developer, as user with ORDS_admin role
SET SERVEROUTPUT ON;
DECLARE
  v_bad PLS_INTEGER := 0;
BEGIN
  FOR r IN (SELECT t.uri_template, h.method, h.source
            FROM user_ords_handlers h
            JOIN user_ords_templates t ON t.id = h.template_id
           JOIN user_ords_modules m ON m.id = t.module_id
           WHERE m.name = 'qsparking.api.v3') LOOP
    BEGIN
      DBMS_SQL.OPEN_CURSOR;
      DBMS_SQL.PARSE(v_c, r.source, DBMS_SQL.NATIVE);
      DBMS_SQL.CLOSE_CURSOR(v_c);
    EXCEPTION WHEN OTHERS THEN
      v_bad := v_bad + 1;
      DBMS_OUTPUT.PUT_LINE(r.method || ' ' || r.uri_template || ' ==> ' || SQLERRM);
      BEGIN DBMS_SQL.CLOSE_CURSOR(v_c); EXCEPTION WHEN OTHERS THEN NULL; END;
    END;
  END LOOP;
  DBMS_OUTPUT.PUT_LINE('handlers with compile errors: ' || v_bad);
END;
/
-- Expected output: handlers with compile errors: 0
```

#### Step 3: Schema Integrity Check
```sql
-- SQLite verification
sqlite3 database/parking_local.db ".schema" | diff - schema.sql
# If diff output is empty, schema matches; if differences, document and migrate

-- Key row count verifications
sqlite3 database/parking_local.db
"SELECT COUNT(*) FROM qspark_users;
SELECT COUNT(*) FROM qspark_bookings;
SELECT COUNT(*) FROM qspark_revenue_collections;
SELECT COUNT(*) FROM qspark_floors;
SELECT COUNT(*) FROM qspark_system_settings;"
```

#### Step 4: Procedure Migration to Oracle (if applicable)
- [ ] Run `oracle/handler_fixes_nov_2026_v4.sql` in SQL Developer
- [ ] Verify all 5 procedures compile: `SHOW ERRORS PROCEDURE qspark_r_*;`
- [ ] Update ORDS handlers via `BEGIN ... END;` blocks (see ORDS Handler Update below)
- [ ] Run compile sweep again: `handlers with compile errors: 0`

#### Step 5: Post-Deploy Data Validation
After deployment (see Deployment Sequence below):
```sql
-- Verify critical data integrity
sqlite3 database/parking_local.db
"SELECT 
  (SELECT COUNT(*) FROM qspark_users) AS user_count,
  (SELECT COUNT(*) FROM qspark_bookings) AS booking_count,
  (SELECT COUNT(*) FROM qspark_revenue_collections) AS revenue_count,
  (SELECT SUM(wallet_balance) FROM qspark_users) AS total_wallet;
"
# Compare against pre-deployment snapshots
```

### Step-by-Step Deployment Sequence (with Owners & Timestamps)

#### T-Minus 24 Hours (Final Preparations)
| Time | Action | Owner |
|------|--------|-------|
| T-24:00 | Final team stand-up; review cutover checklist; confirm all backups verified | Release Engineering Lead |
| T-23:00 | Freeze code deployments; merge only emergency fixes to main | Release Engineering |
| T-22:00 | Final compile sweep: `handlers with compile errors: 0` confirmed | DBA |
| T-21:00 | Final test suite run: `pytest -q` all tests passing | QA Lead |
| T-20:00 | Environment variable review; confirm all `.env` variables correct | DevOps |

#### T-Minus 2 Hours (Freeze & Final Smoke)
| Time | Action | Owner |
|------|--------|-------|
| T-2:00 | Code freeze enforced; no new deployments | Release Engineering |
| T-1:30 | Final smoke test: critical user journeys (login → booking → dashboard) | QA Lead |
| T-1:00 | Verify ORDS handlers compile; run compile sweep | DBA |
| T-0:30 | Verify environment variables loaded; `python run.py` starts without errors | DevOps |

#### T-Minus 0 (Deployment Window Begins)
| Time | Action | Owner |
|------|--------|-------|
| T+0:00 | Apply database migrations (if any); run schema integrity check | DBA |
| T+0:15 | Restart Flask server: `.\.venv\Scripts\python.exe run.py` | DevOps |
| T+0:30 | Verify ORDS procedures loaded; test `/api/system/status` returns 200 | DBA |
| T+1:00 | Critical user journey test: login → view slots → hold slot → view dashboard | QA Lead |

#### T+1 Hour (Initial Health Check)
| Time | Action | Owner |
|------|--------|-------|
| T+1:00 | Validate critical user journeys completed successfully | QA Lead |
| T+1:15 | Monitor error rates (should be 0%); check server logs for any PLS-00049 errors | DevOps |
| T+1:30 | Verify wallet balances correct after any test bookings | DBA |
| T+1:45 | Check audit_logs table has correct entries for any financial operations | DBA |

#### T+24 Hour (Full Validation)
| Time | Action | Owner |
|------|--------|-------|
| T+24:00 | Full functionality validation; all user journeys tested with real data | QA Lead |
| T+24:15 | Issue resolution status review; any open defects documented with resolution ETA | Release Engineering |
| T+24:30 | Go/No-Go decision: all criteria met → Green; any critical issue → Red | Release Engineering Lead |
| T+24:45 | Final sign-off documentation completed; handover to operations complete | Release Engineering Lead |

### Post-Deploy Smoke Test Verification Script/Checklist

#### Smoke Test Script (Run Immediately After Deployment)
```powershell
:: Smoke Test via PowerShell
$base = "http://127.0.0.1:5000"

:: 1. Test system status
$result = Invoke-Request -Uri "$base/api/system/status"
if ($result.StatusCode -eq 200) {
    Write-Host "✅ System status: 200 OK" -ForegroundColor Green
} else {
    Write-Host "❌ System status: $($result.StatusCode)" -ForegroundColor Red
}

:: 2. Test login (POST)
$login = Invoke-Request -Method Post -Uri "$base/login" -Body @{username="pawan.simha"; password="pawan.simha"}
if ($login.StatusCode -eq 200) {
    Write-Host "✅ Login: 200 OK" -ForegroundColor Green
} else {
    Write-Host "❌ Login: $($login.StatusCode)" -ForegroundColor Red
}

:: 3. Test analytics overview (GET - should NOT be 502)
$overview = Invoke-Request -Uri "$base/api/super-admin/analytics/overview"
if ($overview.StatusCode -eq 200) {
    Write-Host "✅ Analytics overview: 200 OK" -ForegroundColor Green
} else {
    Write-Host "❌ Analytics overview: $($overview.StatusCode) (expected 200, not 502)" -ForegroundColor Red
}

:: 4. Test bookings/my (GET)
$bookings = Invoke-Request -Uri "$base/api/bookings/my"
if ($bookings.StatusCode -eq 200) {
    Write-Host "✅ Bookings my: 200 OK" -ForegroundColor Green
} else {
    Write-Host "❌ Bookings my: $($bookings.StatusCode)" -ForegroundColor Red
}

:: 5. Test admin dashboard (GET)
$dashboard = Invoke-Request -Uri "$base/api/admin/dashboard"
if ($dashboard.StatusCode -eq 200) {
    Write-Host "✅ Admin dashboard: 200 OK" -ForegroundColor Green
} else {
    Write-Host "❌ Admin dashboard: $($dashboard.StatusCode)" -ForegroundColor Red
}

:: 6. Verify CSRF token is set (check meta tag via page source or API)
:: ... additional checks

:: Summary
Write-Host "=== SMOKE TEST COMPLETE ==="
```

#### Smoke Test Checklist
- [ ] `/api/system/status` returns 200 JSON with `system_status` field
- [ ] `/api/super-admin/analytics/overview` returns 200 JSON (not 502)
- [ ] `/api/super-admin/analytics/overtime` returns 200 JSON (not 502)
- [ ] `/api/super-admin/analytics/floor-heatmap` returns 200 JSON (not 502)
- [ ] `/api/super-admin/analytics/revenue` returns 200 JSON (not 502)
- [ ] `/api/bookings/my` returns 200 JSON (user's bookings)
- [ ] `/api/admin/dashboard` returns 200 JSON (KPI data)
- [ ] Login succeeds with valid credentials (pawan.simha/pawan.simha)
- [ ] CSRF token present and validated on POST requests
- [ ] Session cookie set with HttpOnly, SameSite=Lax, Secure (HTTPS)
- [ ] Error pages (403, 404, 500) render correctly (not raw errors)
- [ ] No PLS-00049 errors in server logs during smoke test

### Emergency Rollback Plan & Go/No-Go Sign-off Table

#### Rollback Triggers (When to Rollback)
- **Critical**: Any ORDS handler returns 502 after initial smoke test (PLS-00049 not resolved)
- **Critical**: Wallet balances incorrect after deployment (ledger/revenue mismatch)
- **Critical**: Error rate > 5% during T+1 hour monitoring
- **Critical**: User reports data loss or financial discrepancy
- **Warning**: Error rate 1-5% during T+1 hour → monitor; if worsening → rollback
- **Warning**: Any non-critical feature failing (non-critical UI issue, cosmetic bug)

#### Rollback Procedure
1. **T+0**: Announce rollback initiation; stop any ongoing deployments
2. **T+5 minutes**: Switch Flask server to previous version (git checkout prior commit)
   ```bash
   git checkout HEAD~1  # or specific commit hash
   .\.venv\Scripts\python.exe run.py  # restart with previous version
   ```
3. **T+10 minutes**: Verify previous version serves correctly:
   - Test `/api/system/status` → 200
   - Test critical user journeys
   - Verify wallet balances unchanged
4. **T+15 minutes**: Communicate rollback status to stakeholders; document root cause
5. **T+30 minutes**: Decision: re-attempt fix, defer to next deployment window, or continue with degraded functionality
6. **T+1 hour**: Complete rollback documentation; post-mortem scheduled

#### Go/No-Go Sign-Off Table

| Criteria | Go | No-Go | Owner | Timestamp |
|----------|-----|-------|---------|-----------|
| All ORDS procedures compile without errors | ☐ | ☐ | DBA | |
| All critical test suite tests pass | ☐ | ☐ | QA Lead | |
| Security scan: no critical/high vulnerabilities | ☐ | ☐ | Security Lead | |
| Environment variables verified and correct | ☐ | ☐ | DevOps | |
| Database backup verified and restorable | ☐ | ☐ | DBA | |
| Rollback rehearsed and documented | ☐ | ☐ | Release Engineering | |
| Smoke test: all critical endpoints 200 OK | ☐ | ☐ | QA Lead | |
| Performance baseline met (RPS, latency) | ☐ | ☐ | DevOps | |
| Rollback plan approved and documented | ☐ | ☐ | Release Engineering Lead | |
| Stakeholder communication sent | ☐ | ☐ | Release Engineering Lead | |

**Go/No-Go Decision**: If ANY cell in the "No-Go" column is checked, the deployment is ABORTED and rollback procedure initiated. Minimum 3 criteria must be "Go" for deployment to proceed (procedures compile, tests pass, security clean, smoke test passes, environment vars verified).

---
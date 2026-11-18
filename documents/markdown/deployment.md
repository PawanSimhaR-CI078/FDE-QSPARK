# QSPARK — Deployment Guide (Oracle / ORDS)

QSPARK is a Python/Flask process that proxies all data APIs to Oracle REST Data Services (ORDS) against the `NOV_2026_BATCH` schema. There is no SQLite business database, no external payment gateway, no message queue and no separate frontend build server. Read `documents/markdown/technical-spec.md` §16–§18 for the security and financial rules this guide assumes.

## 1. Requirements

| Item | Value |
|---|---|
| Python | 3.11 or newer (verified on CPython 3.14 on Windows) |
| OS | Windows 10/11 or any Linux with Python 3.11+ |
| Disk | ~150 MB (venv + dependencies) |
| Database | Oracle `NOV_2026_BATCH` schema, ORDS module `qsparking.api.v3` |
| Network | One HTTP port behind a TLS-terminating reverse proxy; ORDS reachable from the Flask host |

Node/npm is **not** required. Tailwind is compiled ahead of time.

## 2. Install

```powershell
git clone <repo> QSPARK
cd QSPARK
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On Linux use `.venv/bin/python` in place of `.venv\Scripts\python.exe`.

`requirements.txt` includes Flask, Flask-WTF, waitress, qrcode/Pillow, requests, and the test tooling (pytest, playwright, axe-playwright-python).

## 3. Configure

```powershell
Copy-Item .env.example .env
```

Edit `.env` (never commit it; it is gitignored):

```ini
APP_ENV=production
SECRET_KEY=<64 hex chars>
ORDS_BASE_URL=https://<host>/ords/nov_2026_batch
QSPARK_INTERNAL_TOKEN=<shared internal token for ORDS auth/login>
SESSION_TIMEOUT=3600
MAX_CONTENT_LENGTH=1048576
SESSION_COOKIE_SECURE=1
```

- Generate `SECRET_KEY`: `python -c "import secrets; print(secrets.token_hex(32))"`. `APP_ENV=production` without it raises `RuntimeError` at startup by design.
- `ORDS_BASE_URL` is the ORDS base for the `nov_2026_batch` schema, e.g. `https://ga97be9115f23e9-moviestreamworkshop.adb.ap-mumbai-1.oraclecloudapps.com/ords/nov_2026_batch`.
- `QSPARK_INTERNAL_TOKEN` is shared with ORDS so `POST /api/auth/login` can return the password hash for verification; the hash is never exposed in API responses.
- `SESSION_COOKIE_SECURE=1` only when the browser reaches the site over HTTPS. With plain HTTP local development, leave it at `0` or the session cookie will be dropped.

## 4. Oracle schema deployment

Run the ORDS schema scripts in SQL Developer as the `NOV_2026_BATCH` schema owner, in order:

1. `oracle/01_drop_old.sql` — remove legacy objects
2. `oracle/02_schema.sql` — 11 `QSPARK_*` tables, indexes, triggers, seed row
3. `oracle/03_data.sql` + `oracle/03b_data_fix.sql` — seed data
4. `oracle/04_identity.sql` — identity columns / sequences
5. `oracle/05_package.sql` — PL/SQL package
6. `oracle/07_view_slots_live.sql` — live slot status view
7. `oracle/08a_ords_helpers.sql` → `oracle/08b_ords_reads.sql` → `oracle/08c_ords_writes.sql` — ORDS handlers (run as a set; `08a` alone cascades away all handlers)
8. `oracle/08d_ords_auth.sql` — auth handler
9. `oracle/08e_ords_page_access.sql` — page-access matrix handler

Handlers live under module `qsparking.api.v3`, base path `ords/nov_2026_batch/qsparking/api/v3/`.

## 5. CSS build (only after template/JS changes)

The compiled stylesheet `src/static/css/tailwind.css` is committed. Rebuild when a template or JS file gains a new Tailwind utility class:

```powershell
# one-off download of the standalone CLI (gitignored, ~40 MB)
curl.exe -sSL -o tools\tailwindcss.exe https://github.com/tailwindlabs/tailwindcss/releases/download/v3.4.17/tailwindcss-windows-x64.exe

.\tools\tailwindcss.exe -c tailwind.config.js -i src\static\css\tailwind.input.css -o src\static\css\tailwind.css --minify
```

There is no CDN fallback: if the output is missing or stale, layout utilities silently lose styling. Verify `src/static/css/tailwind.css` is non-empty after a build.

## 6. Run

Development only:

```powershell
.\.venv\Scripts\python.exe run.py      # http://127.0.0.1:5000, debug=True
```

Production (waitress, no debug, no reloader):

```powershell
$env:APP_ENV="production"
.\.venv\Scripts\waitress-serve.exe --listen=0.0.0.0:8000 --call app:create_app
```

Waitress logs to stdout; capture it with your process manager (NSSM, systemd, Task Scheduler, Docker). Keep `debug=False` — the debugger is remote-code-execution if exposed.

## 7. HTTPS and reverse proxy

Terminate TLS in front of waitress (nginx, Caddy, IIS ARR, Cloudflare Tunnel). Requirements:

- Forward `Host` and `X-Forwarded-Proto: https`.
- Set `SESSION_COOKIE_SECURE=1` and `APP_ENV=production` so CSRF's SSL-strict mode is active.
- Keep the app port bound to localhost or a private network only.
- Do not add caching for `/api/*`; responses are session-specific.
- Ensure the Flask host can reach `ORDS_BASE_URL` (outbound HTTPS to Oracle Cloud).

## 8. Backup

Oracle backups are managed at the database level (RMAN, Data Pump, or cloud backup), not by the Flask app. There is no single SQLite file to copy.

- Back up the `NOV_2026_BATCH` schema before every upgrade or schema-affecting change.
- Financial history is never pruned; use `REFUND_REVERSAL` rows, never rewrite history.

## 9. Restore

Restore the Oracle schema from backup using your DBA procedure, then re-deploy ORDS scripts if handlers are missing. After restore:

1. Start the app and verify: `/health` returns `ok`, sign in as Super Admin, check `GET /api/super-admin/reports/revenue-summary` and the wallet ledger.
2. Re-run `seed.py` only if you intentionally restored an empty database (not needed for Oracle).

## 10. Logging and operations

- The app uses Python's standard `logging` through `app.logger`: startup secret-key warning, failed logins (username + remote address, never the password), CSRF rejections, ORDS proxy errors, and unhandled 500s with stack trace server-side only.
- Users see a generic error page/JSON; stack traces are never returned.
- Financial and management writes append `audit_logs` rows (actor, action, old/new values); passwords and hashes are never logged.
- `GET /health` returns `{"service":"QSPARK","status":"ok"}` and is unauthenticated — use it for liveness checks, not as an auth bypass.

## 11. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `RuntimeError: SECRET_KEY must be set when APP_ENV=production` | Set `SECRET_KEY` in `.env` or the service environment |
| `RuntimeError: ORDS_BASE_URL is not set` | Set `ORDS_BASE_URL` in `.env` |
| Login succeeds but immediately redirects to `/login` | `SESSION_COOKIE_SECURE=1` while serving plain HTTP; set it to `0` or enable HTTPS |
| Every POST returns 400 `csrf: true` | Page loaded before the session existed, or the browser dropped the session cookie; reload. If it persists, check cookie domain/`SameSite` and that no proxy strips cookies |
| ORDS 502 / `ORDS_BASE_URL` unreachable | Verify the Flask host can reach `ORDS_BASE_URL`; check the ORDS service status |
| ORDS 555 on a handler | A handler has a SQL/compile error; re-run `oracle/08b_ords_reads.sql` → `oracle/08c_ords_writes.sql` as a set |
| Unstyled page | `src/static/css/tailwind.css` missing/empty — rebuild it (step 5) |
| `qrcode`/Pillow import error | `pip install -r requirements.txt` in the active venv |

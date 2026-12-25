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

`requirements.txt` includes Flask, Flask-WTF, waitress, qrcode/Pillow, docxtpl (revenue DOCX report), requests, and the test tooling (pytest, playwright, axe-playwright-python).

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
SESSION_TIMEOUT=1800
MAX_CONTENT_LENGTH=1048576
SESSION_COOKIE_SECURE=1

# Optional: hard override for the runtime write backend. Leave blank to use
# the qspark_system_settings.WRITE_BACKEND row managed by the Super Admin.
WRITE_BACKEND=

# Required only when WRITE_BACKEND=OIC. Fill these in .env from the IAM
# consumer; never commit real values.
OIC_BASE_URL=
OIC_TOKEN_URL=
OIC_CLIENT_ID=
OIC_CLIENT_SECRET=
OIC_SCOPE=
```

- Generate `SECRET_KEY`: `python -c "import secrets; print(secrets.token_hex(32))"`. `APP_ENV=production` without it raises `RuntimeError` at startup by design.
- `ORDS_BASE_URL` is the ORDS base for the `nov_2026_batch` schema, e.g. `https://ga97be9115f23e9-moviestreamworkshop.adb.ap-mumbai-1.oraclecloudapps.com/ords/nov_2026_batch`.
- `QSPARK_INTERNAL_TOKEN` is shared with ORDS so `POST /api/auth/login` can return the password hash for verification; the hash is never exposed in API responses. Flask also sends it in the `X-QSPARK-Internal-Token` header when reading `WRITE_BACKEND`; ORDS binds that header with `ORDS.DEFINE_PARAMETER`. It is never placed in a URL query string. If this value changes in `.env`, update the `QSPARK_INTERNAL_TOKEN` row in `qspark_system_settings` with the same value and `COMMIT`; no `11.sql` re-run is needed for that row.
- `SESSION_COOKIE_SECURE=1` only when the browser reaches the site over HTTPS. With plain HTTP local development, leave it at `0` or the session cookie will be dropped.
- `WRITE_BACKEND` is an optional hard override. With it blank, `GET/PATCH /api/system/super-admin/write-backend` manages the stored value; a missing or invalid stored value fails closed to `ORDS`. Login, page access, system status and that selector always stay on ORDS.
- OIC uses the OAuth `client_credentials` grant, but this IAM domain requires HTTP Basic client auth: client id and secret go in the `Authorization: Basic` header, and `scope` stays in the form body together with `grant_type`. Client credentials in the body return `401`; omitting `scope` returns `400 invalid_request`. The IAM consumer must allow the configured scope for the activated REST triggers, and `QSPARK_INTERNAL_TOKEN` must still match the database setting used by the write wrappers.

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
10. `oracle/11_write_backend_setting.sql` — `WRITE_BACKEND` seed plus GET/PATCH handlers and the `X-QSPARK-Internal-Token` header parameter for the Super Admin selector. Re-run this script if it was deployed before the 2026-11-26 header-binding update. The GET handler now binds the header with `ORDS.DEFINE_PARAMETER`; older deployed versions read `?internal_token=` or OWA CGI variables and must be replaced before relying on DB-backed `OIC` mode.
11. `oracle/12_audit_log.sql` — additive GET handler `api/system/super-admin/audit-log` for the System page "Recent system changes" table. Deployed 26 Nov 2026; re-running is safe (template/handler replace in place).

Handlers live under module `qsparking.api.v3`, base path `ords/nov_2026_batch/qsparking/api/v3/`.

### 26 Nov 2026 incident — selector GET returned `401 Authentication required`

**Symptom.** `GET .../api/system/super-admin/write-backend` with `X-QSPARK-Internal-Token` returned `401`, while the same URL with `?actor_user_id=1` returned `200 {"write_backend":"ORDS"}`.

**What was ruled out.**
- Wrong Postman variable names and Authorization tab settings — corrected; header name and value were then confirmed exact in Postman Console.
- Stale/mismatched token — `.env` and the Oracle `QSPARK_INTERNAL_TOKEN` row were compared by length and SHA-256 prefix; after correcting the row both were `LEN=43 SHA=46FC2972B1E37BCC`.
- Old query-param handler — `?internal_token=...` also returned `401` after the token fix.
- Postman variable resolution — pasting the raw token directly into the header gave the same `401`.
- Wrong handler — `USER_ORDS_HANDLERS.SOURCE` showed `GET HEADER_OK` with `owa_util.get_cgi_env('HTTP_X_QSPARK_INTERNAL_TOKEN')`.

**Real root cause.** The deployed GET handler read the custom header through OWA CGI variable `HTTP_X_QSPARK_INTERNAL_TOKEN`. In this ORDS environment that CGI value did not reach the PL/SQL block, so `v_in` was null. The handler then fell through to the actor fallback; with no `actor_user_id` it returned `401`. The token value itself was correct.

**Solution.** `oracle/11_write_backend_setting.sql` now declares the header through ORDS directly:

```sql
ORDS.DEFINE_PARAMETER(
  p_module_name        => 'qsparking.api.v3',
  p_pattern            => 'api/system/super-admin/write-backend',
  p_method             => 'GET',
  p_name               => 'X-QSPARK-Internal-Token',
  p_bind_variable_name => 'internal_token',
  p_source_type        => 'HEADER',
  p_param_type         => 'STRING',
  p_access_method      => 'IN');
```

The GET handler then uses `v_in VARCHAR2(200) := :internal_token;` instead of the OWA CGI lookup. The token is still sent only in the request header, never in the URL.

**Verification.** After re-running `11.sql`, the header GET returned `200 {"write_backend":"ORDS"}`. Full Python suite: `122 passed in 2.71s`.

**Follow-up.** If `QSPARK_INTERNAL_TOKEN` ever needs changing, update `.env` and the Oracle row to the same value and `COMMIT`, and set the Postman **Current Value**. A token-only change does not require re-running `11.sql`.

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
.\.venv\Scripts\python.exe run.py      # http://localhost:8000, debug=False
```

`Qspark ORDS.bat` does the same (creates/uses `.venv`, installs `requirements.txt`, sets `PORT=8000`) and opens `http://localhost:8000/` in the browser.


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
| ORDS 555 on a write handler | Check for `:body` (CLOB) passed directly to a `VARCHAR2` parameter such as `qspark_audit(..., p_new, ...)`; wrap it in `DBMS_LOB.SUBSTR(:body, 4000, 1)`. Re-run `oracle/08b_ords_reads.sql` → `oracle/08c_ords_writes.sql` as a set |
| Writes fail with 502 `OIC request failed` / `OIC token unavailable` | Check `OIC_BASE_URL`, `OIC_TOKEN_URL`, Basic client credentials and scope; confirm IAM allows the scope for the REST triggers |
| Writes fail with 502 `OIC operation not mapped` | The Flask path is outside the 31-operation pass-through registry; use ORDS or add a mapped operation after approval |
| Switch controls show "Managed by environment" | `WRITE_BACKEND` is set in `.env`; clear it and restart to let the Super Admin manage the stored value |
| Unstyled page | `src/static/css/tailwind.css` missing/empty — rebuild it (step 5) |
| "Recent system changes" shows a network error | `oracle/12_audit_log.sql` not deployed (ORDS 404) — run step 11 |
| Audit GET returns ORDS 555 | Handler compile error; check that `RETURNING CLOB` is only on the outer `JSON_ARRAYAGG`, then re-run step 11 |
| `qrcode`/Pillow import error | `pip install -r requirements.txt` in the active venv |

## 12. Docker deployment (verified)

QSPARK is packaged as a Docker image and transferred to the training VM as a tar archive. This records what was actually built and run; there is no CI/CD pipeline, no nginx, and no SQLite database involved — the container talks to Oracle `NOV_2026_BATCH` through ORDS using the mounted `.env`.

### Image

- **Dockerfile**: base `python:3.11-slim`, creates `/app/.venv`, installs `requirements.txt`, `EXPOSE 8080`, `CMD ["python", "run.py"]`.
- **run.py**: calls `load_dotenv()` and reads the `PORT` environment variable, default `8000` (the prebuilt `qspark_1.0.0.tar` image predates this and listens on `8080`).
- The container therefore runs Flask's **development server**, not waitress. Acceptable for the allotted demo; use the waitress entry point (§6) for a real production deployment.

### Build and save (project root, PowerShell)

```powershell
docker build --platform linux/amd64 -t qspark:1.0.0 .
docker save -o qspark_1.0.0.tar qspark:1.0.0
```

The saved archive is roughly 271 MB. `*.tar` is excluded by `.gitignore`, so the image is never committed.

### SSH key

The private key lives in the `vm-ssh-keys@30-11-26` subfolder, not in the project root:

```
C:\Users\PawanSimha\Conneqtion\Internship\FDE - Projects\QSPARK - Parking Management System\vm-ssh-keys@30-11-26\ssh-key-2026-11-30.key
```

The public key sits alongside it as `ssh-key-2026-11-30.key.pub`. `vm-ssh-keys*/` is in `.gitignore`. Always quote the full path in PowerShell. From the project root, define the path once to keep the commands readable:

```powershell
$key = "C:\Users\PawanSimha\Conneqtion\Internship\FDE - Projects\QSPARK - Parking Management System\vm-ssh-keys@30-11-26\ssh-key-2026-11-30.key"
```

### Transfer to the VM

Target: `opc@152.67.22.172` (hostname `temp-training-vm`, AMD64).

```powershell
scp -i $key qspark_1.0.0.tar opc@152.67.22.172:/home/opc/
scp -i $key .env opc@152.67.22.172:/home/opc/qspark.env
```

### Prepare the folder on the VM

```bash
ssh -i <key path> opc@152.67.22.172
mkdir -p /home/opc/qspark
mv /home/opc/qspark_1.0.0.tar /home/opc/qspark/
mv /home/opc/qspark.env /home/opc/qspark/.env
chmod 600 /home/opc/qspark/.env
```

The `.env` needs: `APP_ENV=production`, `SECRET_KEY` (64 hex chars), `ORDS_BASE_URL`, `QSPARK_INTERNAL_TOKEN`, `SESSION_TIMEOUT`. Set `SESSION_COOKIE_SECURE=0` for plain-HTTP access; use `1` only when the app is behind HTTPS.

### Load and run

```bash
docker load -i /home/opc/qspark/qspark_1.0.0.tar    # "Loaded image: qspark:1.0.0"

docker run -d --name qspark --restart unless-stopped \
  -v /home/opc/qspark/.env:/app/.env:ro \
  -p 10.0.0.121:8111:8080 \
  qspark:1.0.0
```

Port **8111** is the allotted "Parking Slot Booking" port (row 11 of `docs/application_deployment_guide.md`). The mapping binds the container to the VM's own interface IP `10.0.0.121`, so it listens on the VM (not loopback) and is reachable at `http://152.67.22.172:8111` through OCI's 1:1 NAT. `127.0.0.1` and `0.0.0.0` are for local runs only; on the VM bind the VM IP. The container runs Flask's development server with no TLS, so public exposure is demo-grade only.

### Verify

```bash
docker ps                                              # qspark  Up  10.0.0.121:8111->8080/tcp
docker logs qspark                                      # Flask dev server on 0.0.0.0:8080
curl -i http://10.0.0.121:8111/                         # HTTP 200 (from the VM)
curl -i http://152.67.22.172:8111/                       # HTTP 200 (from anywhere)
```

### Updating and rollback

Build and save a new tag, transfer, then swap the container:

```powershell
docker build --platform linux/amd64 -t qspark:1.0.1 .
docker save -o qspark_1.0.1.tar qspark:1.0.1
scp -i $key qspark_1.0.1.tar opc@152.67.22.172:/home/opc/
```

```bash
docker load -i /home/opc/qspark_1.0.1.tar
docker stop qspark && docker rm qspark
# re-run the docker run command above with the new tag
```

To roll back, run the older tag the same way (`qspark:1.0.0`). The old image stays loaded until you `docker rmi` it, so rollback needs no re-transfer.

Commit `435e4f5` recorded this deployment.

### Current access

Container `qspark` is bound to the VM's interface IP `10.0.0.121:8111->8080/tcp` and answers HTTP 200. The live URL is:

```
http://152.67.22.172:8111
```

It is reachable from any machine because the container listens on the VM IP `10.0.0.121` and OCI's 1:1 NAT maps the public address `152.67.22.172` to it. The OCI security list already allows the 81xx range (other apps on 8102/8105 answer publicly), so no firewall change was needed. Bind the VM IP, not loopback, on this VM.

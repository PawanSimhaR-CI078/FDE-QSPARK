# QSPARK — Docker / VM Deployment Runbook

This is the operational runbook for building the QSPARK container, shipping it to the
training VM, and running it on the allotted port. It covers the Docker/VM mechanics only.

For the application architecture (Oracle `NOV_2026_BATCH` schema via ORDS, required
environment variables, security and financial rules) read
`documents/markdown/deployment.md` and `documents/markdown/technical-spec.md`.

**There is no SQLite database in QSPARK.** All data lives in Oracle and is reached
through ORDS. The container holds no database file and no volume for one — the only
thing mounted at runtime is the read-only `.env`. There is no admin seed and no default
credentials; accounts are created by the Super Admin through the application.

---

## 1. Overview

| Item | Value |
|---|---|
| App | QSPARK Smart Parking Slot Booking |
| Stack | Flask (Python 3.11, `python:3.11-slim` base), Jinja2, compiled Tailwind, ORDS-backed data |
| Image tag | `qspark:1.0.0` |
| Image tar | `qspark_1.0.0.tar` (~271 MB) |
| Container port | `8080` (Dockerfile `EXPOSE 8080`; `run.py` reads `PORT`, default 8080) |
| Host port | `8111`, published on `0.0.0.0` (public: `http://152.67.22.172:8111`) |
| VM | `152.67.22.172`, user `opc`, hostname `temp-training-vm` |
| VM folder | `/home/opc/qspark/` (holds the tar and `.env`) |
| Runtime entry | `python run.py` (Flask server; see the dev-server caveat in §8) |

The VM is AMD/x86_64, so the image must be built for `linux/amd64`.

### Current status (verified)

Container `qspark` is running on `152.67.22.172` published on `0.0.0.0:8111->8080/tcp` and returns HTTP 200. The live URL is `http://152.67.22.172:8111`, reachable publicly — the OCI security list already allows the 81xx range (other apps on 8102/8105 answer publicly too). If you later add a TLS reverse proxy, rebind to `127.0.0.1:8111:8080` so the app is reachable only through the proxy.

---

## 2. Prerequisites

- Docker Desktop installed and running on the developer workstation (Windows).
- The project repository checked out locally.
- The VM SSH private key:
  `C:\Users\PawanSimha\Conneqtion\Internship\FDE - Projects\QSPARK - Parking Management System\vm-ssh-keys@30-11-26\ssh-key-2026-11-30.key`
  (the matching `.pub` sits next to it). Note the `vm-ssh-keys@30-11-26` subfolder — the key is
  **not** in the project root.
- A filled-in `.env` in the project root (see §7).
- SSH access confirmed once before shipping:

```powershell
ssh -i "C:\Users\PawanSimha\Conneqtion\Internship\FDE - Projects\QSPARK - Parking Management System\vm-ssh-keys@30-11-26\ssh-key-2026-11-30.key" opc@152.67.22.172
```

---

## 3. Build the image

From the project root, in PowerShell:

```powershell
docker build --platform linux/amd64 -t qspark:1.0.0 .
```

`--platform linux/amd64` matters: the VM is x86_64. A default-architecture build on an
ARM machine produces an image the VM rejects with `exec format error` (§9).

The Dockerfile creates `/app/.venv`, installs `requirements.txt`, sets
`ENV PATH="/app/.venv/bin:$PATH"`, exposes `8080` and starts with
`CMD ["python", "run.py"]`.

---

## 4. Save the image and transfer it to the VM

### 4.1 Save

```powershell
docker save -o qspark_1.0.0.tar qspark:1.0.0
```

The tar is roughly 271 MB. **Never gzip it through a PowerShell pipe** — `docker save | gzip`
can corrupt the stream on Windows. Ship the plain `.tar`; `docker load` reads it directly.

### 4.2 Transfer the tar and the `.env`

```powershell
$key = "C:\Users\PawanSimha\Conneqtion\Internship\FDE - Projects\QSPARK - Parking Management System\vm-ssh-keys@30-11-26\ssh-key-2026-11-30.key"

scp -i $key qspark_1.0.0.tar opc@152.67.22.172:/home/opc/
scp -i $key .env opc@152.67.22.172:/home/opc/qspark.env
```

The `.env` is sent as `qspark.env` and renamed on the VM, so the local file name does not
collide with anything else during transfer.

---

## 5. Prepare the VM folder

Over SSH:

```bash
mkdir -p /home/opc/qspark
mv /home/opc/qspark_1.0.0.tar /home/opc/qspark/
mv /home/opc/qspark.env /home/opc/qspark/.env
chmod 600 /home/opc/qspark/.env
```

`chmod 600` keeps the secrets in `.env` readable only by `opc`.

---

## 6. Load the image

```bash
docker load -i /home/opc/qspark/qspark_1.0.0.tar
```

Expected output ends with:

```
Loaded image: qspark:1.0.0
```

---

## 7. Run the container

```bash
docker run -d --name qspark --restart unless-stopped \
  -v /home/opc/qspark/.env:/app/.env:ro \
  -p 8111:8080 \
  qspark:1.0.0
```

- The `.env` is mounted **read-only** at `/app/.env`; `run.py` loads it with `load_dotenv()`.
  Secrets stay out of the image.
- `-p 8111:8080` publishes the container's `8080` on all interfaces, so the app is reachable at
  `http://152.67.22.172:8111`. Port `8111` is the allotted "Parking Slot Booking" port
  (row 11 of `docs/application_deployment_guide.md`). This matches how the other deployed apps
  (8102, 8105) are reachable. Use `-p 127.0.0.1:8111:8080` instead only when a TLS reverse
  proxy fronts the app and you want it reachable solely through the proxy. The app is Flask's
  development server with no TLS, so public exposure is demo-grade.
- `--restart unless-stopped` keeps the container up across VM reboots.

### `.env` for this deployment

Full variable reference: `documents/markdown/deployment.md` §3. The values that matter here:

| Variable | Value for this VM |
|---|---|
| `APP_ENV` | `production` |
| `SECRET_KEY` | 64 hex chars — `python -c "import secrets;print(secrets.token_hex(32))"` |
| `ORDS_BASE_URL` | the `nov_2026_batch` ORDS base URL |
| `QSPARK_INTERNAL_TOKEN` | shared token, must match the `qspark_system_settings` row |
| `SESSION_TIMEOUT` | e.g. `1800` |
| `SESSION_COOKIE_SECURE` | `0` for plain HTTP; `1` only when a TLS proxy sits in front |

With `APP_ENV=production`, a missing `SECRET_KEY` makes the app raise at startup — that is
by design, not a deployment bug.

---

## 8. Verify

Run these on the VM:

```bash
docker ps --filter name=qspark
```

Expected: the container is `Up`, with the port mapping `0.0.0.0:8111->8080/tcp`.

```bash
docker logs qspark
```

Expected: the Flask startup banner, listening on `0.0.0.0:8080`.

```bash
curl -i http://127.0.0.1:8111/
curl -i http://152.67.22.172:8111/
```

Expected: `HTTP/1.1 200 OK` and the QSPARK page HTML, from both the VM loopback and the public IP.

A confirmed deployment looks exactly like this:

- `docker ps` shows `Up` and `0.0.0.0:8111->8080/tcp`
- `docker logs qspark` shows the Flask server on `0.0.0.0:8080`
- `curl http://152.67.22.172:8111/` returns `200`

The app is public, so open `http://152.67.22.172:8111/` directly from any machine — no tunnel
needed. (If you switched to the loopback binding for a reverse proxy, use
`ssh -i <key> -L 8111:127.0.0.1:8111 opc@152.67.22.172` and browse `http://127.0.0.1:8111/` instead.)

### Dev-server caveat

The container runs the Flask development server (`python run.py`), not a production WSGI
server. That is acceptable for the allotted demo but not for real production traffic. The
production alternative is:

```bash
waitress-serve --listen=0.0.0.0:8080 --call app:create_app
```

(as documented in `documents/markdown/deployment.md`). Switching to it is a Dockerfile/CMD
change, not a runtime flag.

---

## 9. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `exec format error` when starting the container | Image built for the wrong CPU architecture | Rebuild with `docker build --platform linux/amd64 -t qspark:1.0.0 .`, save, re-ship |
| `port is already allocated` / bind error | Something else owns 8111 | `ss -tulpn` on the VM to see the owner; do not borrow another port without the VM owner's approval |
| Page not reachable from the PC | Container bound to `127.0.0.1`, or the OCI security list blocks the port | Use `-p 8111:8080` for public access; confirm the security list allows 81xx (8102/8105 answer publicly) |
| Container starts then exits immediately | App crashed, usually bad/missing `.env` or unreachable ORDS | `docker logs qspark` for the traceback; fix `.env`, then rerun |
| `Permission denied (publickey)` on `ssh`/`scp` | Wrong key path or file permissions on the key | Use the full key path in `vm-ssh-keys@30-11-26\`; on the VM use `sudo` for Docker if `opc` is not in the `docker` group |

---

## 10. Updating and rollback

For a new version:

1. Build with a new tag, e.g. `qspark:1.0.1`.
2. `docker save -o qspark_1.0.1.tar qspark:1.0.1`.
3. `scp` the tar to `/home/opc/qspark/`.
4. On the VM: `docker load -i /home/opc/qspark/qspark_1.0.1.tar`.
5. Replace the container:

```bash
docker stop qspark && docker rm qspark
docker run -d --name qspark --restart unless-stopped \
  -v /home/opc/qspark/.env:/app/.env:ro \
  -p 8111:8080 \
  qspark:1.0.1
```

6. Re-run the §8 checks.

Keep the previous tag's tar and image on disk until the new one is confirmed. Rollback is
the same stop/rm/run sequence pointing at the old tag (e.g. `qspark:1.0.0`); no data is
touched because there is no local database.

There is **no CI/CD pipeline** for this project. Deployments are the manual steps in this
runbook.

---

## 11. Port and scope rules

Only port `8111` is allotted to QSPARK (row 11, "Parking Slot Booking", in
`docs/application_deployment_guide.md`). Use no other port, and do not change the mapping
without the VM owner's confirmation. The image is tagged `1.0.0`; `*.tar` artifacts and
`vm-ssh-keys*/` are gitignored and are never committed.

Git commit `435e4f5` documents this deployment.

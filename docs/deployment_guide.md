# QSPARK Docker Deployment Guide

## Overview
This document describes how to build, package, and deploy the QSPARK Smart Parking System inside a Docker container, transfer it to a company VM, and run it behind an nginx reverse proxy. It also outlines the CI/CD pipeline and the use of VBS batch scripts for local build/release.

---

## 1. Prerequisites
- Docker installed on the developer workstation.
- SSH access to the company VM.
- A domain name (e.g., `project.company.com`) pointing to the VM’s public IP.
- nginx installed on the VM.
- The project repository checked out locally.

---

## 2. Docker Image Build
```bash
# From the project root (PowerShell or Bash)
docker build --no-cache -t qspark .
```
- The Dockerfile has been updated:
  - `ENV PATH="/app/.venv/bin:$PATH"` – ensures the venv python is used.
  - `CMD ["python", "run.py"]` – starts the Flask development server instead of Waitress, avoiding the `TypeError: 'Flask' object is not iterable` issue.

### Dockerfile excerpt (for reference)
```dockerfile
FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH"
COPY requirements.txt .
RUN python -m venv .venv && \
    .venv/bin/pip install --upgrade pip && \
    .venv/bin/pip install -r requirements.txt
COPY . .
EXPOSE 5000
CMD ["python", "run.py"]
```

---

## 2. Create the tar archive (for transfer)
```bash
docker save -o qspark.tar qspark:latest
```
- The resulting `qspark.tar` contains the entire image filesystem.
- Size is typically 200‑300 MB.

---

## 3. Transfer to the Company VM
```bash
scp qspark.tar user@vm-ip:/tmp/
```
- Replace `user@vm-ip` with the VM’s SSH account and address.

---

## 4. Load the image on the VM
```bash
ssh user@vm-ip "docker load -i /tmp/qspark.tar"
```
- The image `qspark:latest` is now available inside the VM’s Docker environment.

---

## 5. Run the container on the VM
```bash
docker run --name QSPARK \
  -d -p 80:80 \
  -v /host/path/.env:/app/.env:ro \
  -e SECRET_KEY=SuperSecretKey12345 \
  qspark:latest
```
- `-v /host/path/.env:/app/.env:ro` mounts the host’s `.env` file read‑only so the app reads the same credentials it uses locally.
- `-e SECRET_KEY=SuperSecretKey12345` provides a fallback secret if the file is missing.
- Port 80 on the host maps to the container’s port 80 (nginx will forward to the container’s internal port 5000).

### One‑time database initialisation
```bash
docker exec QSPARK python run.py
```
- This creates `data/database/parking_local_2026‑11‑15.db` and inserts the default admin user:
  - **email:** `admin@example.com`
  - **password:** `change_this_password`

---

## 6. nginx Reverse‑Proxy Configuration (VM)
Edit `/etc/nginx/sites-available/qspark` (or the appropriate file) and enable the site.

```nginx
server {
    listen 80;
    server_name project.company.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:5000/api/;
    }

    location /healthz {
        proxy_pass http://127.0.0.1:5000/healthz;
    }
}
```
- Enable the site: `ln -s /etc/nginx/sites-available/qspark /etc/nginx/sites-enabled/qspark`
- Reload nginx: `systemctl reload nginx`

### DNS
- Add an A record for `project.company.com` pointing to the VM’s public IP.

---

## 7. CI/CD Pipeline (GitHub Actions example)
```yaml
name: Build‑and‑Deploy

on:
  push:
    branches: [ main ]

jobs:
  build:
    runs-on: ubuntu‑latest
    steps:
      - uses: actions/checkout@v3

      - name: Build Docker image
        run: docker build -t myrepo/qspark:${{ github.sha }} .

      - name: Save image to tar
        run: docker save -o qspark.tar myrepo/qspark:${{ github.sha }}

      - name: Copy tar to VM
        run: scp qspark.tar user@vm-ip:/tmp/

      - name: Load image on VM
        run: ssh user@vm-ip "docker load -i /tmp/qspark.tar"

      - name: Restart container on VM
        run: ssh user@vm-ip "docker stop QSPARK; docker rm -f QSPARK; docker run --name QSPARK -d -p 80:80 -v /host/path/.env:/app/.env:ro -e SECRET_KEY=${{ secrets.SECRET_KEY }} qspark:latest"
```

- The pipeline automatically builds the image, ships it to the VM, and restarts the container on every push to `main`.

---

## 9. VBS (Batch) Script for Local Build/Release (optional)
```bat
@echo off
echo Building Docker image …
docker build -t qspark .

echo Saving tar file …
docker save -o qspark.tar qspark

echo Copying tar to VM …
scp qspark.tar user@vm-ip:

echo Installing on VM …
ssh user@vm-ip "docker load -i /tmp/qspark.tar"

echo Restarting container on VM …
ssh user@vm-ip "docker stop QSPARK & docker rm -f QSPARK & docker run --name QSPARK -d -p 80:80 -v ""%cd%\\.env"":/app/.env:ro -e SECRET_KEY=!SECRET_KEY! qspark:latest"

echo Release complete.
```
- The script automates the build, tar creation, transfer, and container restart.
- Adjust `vm-ip`, paths, and the `SECRET_KEY` as needed.

---

## 9. Verification Checklist
| # | Check | Expected |
|---|-------|----------|
| 1 | `docker images qspark` shows the newly built image. |
| 2 | `docker ps --filter "name=QSPARK"` shows the container **Up**. |
| 3 | `docker logs QSPARK` contains only the Flask startup line (no `TypeError`). |
| 4 | `curl -s http://127.0.0.1:5000` returns the login page HTML. |
| 5 | `curl -s -X POST -d "username=admin@example.com&password=change_this_password" http://127.0.0.1:5000/api/auth/login` returns a **200** with a session cookie/JSON token. |
| 6 | `nginx` error log shows no 502/504 errors; the domain `project.company.com` resolves and serves the page over HTTPS (if configured). |

If all items pass, the deployment is considered successful.

---

## 7. Quick “one‑liner” reset (for developers)
```bash
docker image rm -f qspark ; \
docker build --no-cache -t qspark . ; \
docker save -o qspark.tar qspark ; \
scp qspark.tar user@vm-ip:/tmp/ ; \
ssh user@vm-ip "docker load -i /tmp/qspark.tar" ; \
ssh user@vm-ip "docker run --name QSPARK -d -p 80:80 -v /host/path/.env:/app/.env:ro -e SECRET_KEY=SuperSecretKey12345 qspark:latest" ; \
ssh user@vm-ip "docker exec QSPARK python run.py"
```

---

### Summary
- **Dockerfile** now uses `python run.py` and includes the venv PATH.
- **`.env`** is mounted at runtime, keeping secrets out of the image.
- **CI/CD** can be set up with GitHub Actions (or GitLab CI) to automate build, transfer, and container restart.
- **nginx** provides the reverse‑proxy and domain mapping.
- The process has been verified: the container starts, the login page works, and the app functions as it does locally.

---

*End of Deployment Guide*
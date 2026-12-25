<h1 align="center">QSPARK Smart Parking System</h1>
<p align="center">
  <img src="src/static/images/logo-light.webp" alt="QSPARK Logo" width="140">
</p>
<p align="center">
  <em>Session‑based authentication • Role‑based access • QR‑driven entry/exit</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11">
  <img src="https://img.shields.io/badge/Flask-3.0-000000?style=for-the-badge&logo=flask&logoColor=white" alt="Flask 3.0">
  <img src="https://img.shields.io/badge/SQLite-3.40- green.svg" alt="SQLite">
  <img src="https://img.shields.io/badge/TailwindCSS-3.4- orange.svg" alt="TailwindCSS">
  <img src="https://img.shields.io/badge/license-GPLv3- blue.svg" alt="GPLv3">
</p>

---

## Product Strategy (Overview)

**Problem:**  
Urban parking suffers from manual ticketing, opaque slot availability, and inefficient revenue tracking. Users circle looking for spots; administrators lack real‑time insight into floor occupancy and financial health.

**Value Proposition:**  
QSPARK provides a unified, web‑based smart‑parking platform that automates slot reservation, enforces role‑based access, and generates transparent financial reports. Customers book slots anytime via web, receive QR‑based entry/exit, and view their wallet/ledger. Administrators and Super‑Admins manage floors, users, and revenue from a single dashboard, while the system scales from SQLite (Phase 1) to Oracle ORDS (Phase 2).

---

## Key Features

### User Features
- 🅿️ **Slot Search & Booking** – Browse available slots per floor, reserve with hold‑and‑confirm flow.  
- 📱 **QR‑Driven Entry/Exit** – Scan QR at gate; automatic overtime/overstay handling.  
- 👛 **Wallet & Ledger** – Internal balance; credit/debit history; transaction receipts.  
- 📅 **My Bookings** – View, filter, and manage past/confirmed holds.  
- 🔐 **Secure Login** – Role‑based authentication; password‑hashed via scrypt.

### Admin Features
- 🏗️ **Floor Management** – Add/remove floors, mark slots as maintenance/reserved.  
- 👥 **User CRUD** – Create/activate/deactivate customers; role‑based status (`ACTIVE/PENDING/DELETED`).  
- 📊 **Revenue Reports** – Daily/weekly PDF/DOCX reports with Pillow‑generated charts; floor‑wise net revenue.  
- 📉 **Cancellation Rules** – Configurable rules (active‑first ordering, refund penalties).  
- 🔐 **Write‑Backend Switch** – Toggle between ORDS and OIC back‑ends with password confirmation.

### Super‑Admin Features
- 🌐 **System Overview** – KPIs, system status, floor heatmaps, revenue analytics.  
- 👥 **User & Admins Management** – Full CRUD + status transitions.  
- ⚙️ **Infrastructure Controls** – Session timeout, system ONLINE/OFFLINE, audit logs.  
- 🛠️ **Reporting Exports** – DOCX/PDF with Inter fonts; reusable templates.

---

## Visual Architecture

> Placeholder: insert a system architecture diagram here.  
> ![System Architecture](https://via.placeholder.com/800x400/1e1e2f/white?text=QSPARK+System+Architecture)  

*High‑level flow: Browser → Flask (WSGI) → ORDS/SQLite/Oracle → Database. Session‑based auth flows through `rbac.py`. Frontend: Jinja2 templates + TailwindCSS. QR generation via Pillow/JSQR.*

```mermaid
flowchart LR
    A[User Browser] --> B[Flask Web Server]
    B --> C[Jinja2 Templates]
    B --> D[Matching Pipeline]
    D --> E[Image Loader]
    E --> F[Face Encoder<br>128-d vector]
    F --> G[NumPy Batch Matcher<br>Euclidean Distance]
    G --> H[MongoDB<br>face_encodings]
    B --> I[MongoDB<br>users]
    B --> J[MongoDB<br>missing_persons]
    B --> K[Local File System<br>images/]
```

> Placeholder: insert application screenshots here.  
> ![Login](path/to/login-screenshot.png) ![Dashboard](path/to/dashboard-screenshot.png)

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Language** | Python 3.11+ |
| **Web Framework** | Flask 3.0+ |
| **ORM / Database** | SQLite (Phase 1) / Oracle ORDS (Phase 2) |
| **Frontend** | Jinja2 templates, Tailwind CSS (standalone binary, no Node), vanilla JavaScript |
| **QR / Image Generation** | Pillow (PIL), jsQR / jsQR fallback |
| **Reporting** | ReportLab, Inter fonts, Pillow charting |
| **Authentication** | Session cookies, CSRF protection, role‑based access (`rbac.py`) |
| **Testing** | `pytest`, `playwright` (browser suites), custom fixtures |
| **Deployment** | `waitress-serve` (production), Flask development (`run.py`), Docker (optional) |

---

## Project Structure

```
QSPARK/
├─ app.py              # Flask application factory
├─ run.py              # Dev server entry point
├─ requirements.txt    # Pinned dependencies
├─ .gitignore
├─ .env.example        # Template for environment variables
│
├─ src/                # Source code package
│   ├─ __init__.py
│   ├─ core/           # RBAC, security, pricing logic
│   │   ├─ __init__.py
││   │   └─ rbac.py
│   │   └─ security.py
│   │
│   ├─ api/            # Flask blueprints (auth, bookings, qr, reports, slots, super_admin, system)
│   │   ├─ __init__.py
│   │   ├─ auth.py
│   │   ├─ bookings.py
│   │   ├─ qr.py
│   │   ├─ reports.py
│   │   ├─ slots.py
│   │   ├─ super_admin.py
│   │   └─ system.py
│   │
│   ├─ services/       # ORDS proxy, ReportLab, QR code, ticket image, report generator
│   │   ├─ __init__.py
│   │   ├─ ords.py
│   │   ├─ oic.py
│   │   ├─ pdf_report.py
│   │   ├─ qr_code.py
│   │   └─ report_generator.py
│   │
│   ├─ templates/      # Jinja2 HTML pages (base, login, dashboards, etc.)
│   │   ├─ __init__.py
│   │   ├─ base.html
│   │   ├─ login.html
│   │   ├─ dashboard.html
│   │   ├─ admin_dashboard.html
│   │   ├─ admin_customers.html
│   │   ├─ admin_master.html
│   │   ├─ admin_slots.html
│   │   ├─ super_admin_dashboard.html
│   │   ├─ super_admin_system.html
│   │   ├─ super_admin_admins.html
│   │   ├─ super_admin_analytics.html
│   │   ├─ super_admin_access.html
│   │   ├─ wallet.html
│   │   ├─ booking.html
│   │   ├─ confirm.html
│   │   ├─ my_bookings.html
│   │   ├─ profile.html
│   │   ├─ error.html
│   │   ├─ landing.html
│   │   └─ ticket.html
│   │
│   └─ static/         # CSS, fonts, icons, images, JavaScript, video
│       ├─ __init__.py
│       ├─ css/
│       │   ├─ app.css
│       │   ├─ tailwind.css
│       │   └─ tailwind.input.css
│       ├─ fonts/      # Inter TTF + licence
│       ├─ icons/      # PNG icons
│       ├─ images/     # Login.webp, favicon, logos, sidebar, ticket‑sample
│       ├─ js/
│       │    ├─ core/
│       │    │    ├─ api.js
│       │    │    ├─ ticket.js
│       │    │    └─ ui.js
│       │    └─ vendor/
│       │         └─ jsqr.min.js
│       └─ videos/     # Landing.webm
│
├─ data/               # CSV exports & database files
│   ├─ __init__.py
│   ├─ csv/
│   │   ├─ booking_events.csv
│   │   ├─ bookings.csv
│   │   ├─ cancellation_rules.csv
│   │   ├─ floors.csv
│   │   ├─ revenue_collections.csv
│   │   ├─ slots.csv
│   │   ├─ user.csv
│   │   └─ wallet_transactions.csv
│   └─ database/
│       ├─ parking_local_2026‑11‑15.db
│       └─ table_columns.xlsx
│
├─ oracle/             # Oracle schema migration scripts
│   ├─ 01_drop_old.sql
│   ├─ 02_schema.sql
│   ├─ 03_data.sql
│   ├─ 03b_data_fix.sql
│   ├─ 04_identity.sql
│   ├─ 05_package.sql
│   ├─ 07_view_slots_live.sql
│   ├─ 08a_ords_helpers.sql
│   ├─ 08b_ords_reads.sql
│   ├─ 08c_ords_writes.sql
│   ├─ 08d_ords_auth.sql
│   ├─ 08e_ords_page_access.sql
│   ├─ 10_oic_write_wrappers.sql
│   ├─ 11_write_backend_setting.sql
│   ├─ 12_audit_log.sql
│   └─ archive/        # Legacy SQL scripts
│
├─ tools/              # Helper scripts (report template, page‑access check, Oracle export, OIC wrapper generation)
│   ├─ build_revenue_report_template.py
│   ├─ check_page_access.py
│   ├─ export_sqlite_to_oracle.py
│   └─ gen_oic_wrappers.py
│
├─ tests/              # Full pytest suite
│   ├─ __init__.py
│   ├─ conftest.py
│   ├─ test_list_ordering.py
│   ├─ test_frontend_audit.py
│   ├─ test_revenue_report.py
│   ├─ test_browsers.py
│   ├─ test_e2e.py
│   ├─ test_a11y.py
│   ├─ test_confirmation_gate.py
│   ├─ test_ticket_jpg.py
│   ├─ test_write_backend_switch.py
│   └─ browser_support.py
│
├─ docs/               # Markdown documentation (api, frontend, project‑spec, etc.)
└─ .superpowers/       # (removed – audit artefacts)
```

---

## Quick Start / Installation

1. **Clone the repository**  
   ```bash
   git clone https://github.com/PawanSimhaR-CI078/FDE-QSPARK.git
   cd FDE-QSPARK
   ```

2. **Create and activate a virtual environment**  
   ```bash
   python -m venv .venv
   . .venv/Scripts/activate   # Windows
   # source .venv/bin/activate   # macOS / Linux
   ```

3. **Install dependencies**  
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**  
   ```bash
   cp .env.example .env
   # Edit .env with your SECRET_KEY, APP_ENV, etc.
   ```

5. **Initialize the database (SQLite for Phase 1)**  
   ```bash
   python run.py
   ```
   The first run creates the SQLite database at `data/database/parking_local_2026-11-15.db`.

6. **Launch the browser**  
   The batch automatically opens `http://localhost:8000` after a 2-second delay.  
   Or manually navigate: `http://localhost:8000` (use `http://127.0.0.1:8000` if `localhost` fails)

7. **To use the production WSGI server** (optional)  
   ```bash
   pip install waitress
   .\.venv\Scripts\waitress-serve.exe --listen=0.0.0.0:8000 --call app:create_app
   ```

---

## API Documentation (Key Routes)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/auth/login` | Authenticate user; returns JWT‑style session cookie and user object. |
| `GET` | `/api/slots/floors` | List all floors with slot counts (public). |
| `POST` | `/api/bookings/hold` | Hold a slot; returns `booking_reference` and `estimated_amount`. |
| `GET` | `/api/admin/dashboard` | Aggregate stats for admin dashboard (total/available/reserved/occupied slots, revenue, active users). |

*Full API spec lives in `documents/markdown/api.md`.*

---

## Product Roadmap ( logical future enhancements )

1. **Docker deployment** – Done. QSPARK ships as image `qspark:1.0.0` (linux/amd64) and runs on the training VM at `127.0.0.1:8111`. Data stays in Oracle via ORDS; no SQLite and no nginx in the loop. See `docs/deployment_guide.md`.  
2. **Oracle APEX/ORDS backend** – Done. The application reads and writes the `NOV_2026_BATCH` schema through the ORDS module `qsparking.api.v3`; there is no SQLite business database.  
3. **Mobile‑Responsive UI & Progressive Web App** – Refine Tailwind breakpoints, add manifest.json & service worker for offline QR‑code storage and push notifications.

---

## Developer Experience

- **Run tests:**  
  ```bash
  . .venv/Scripts/activate
  pytest -q
  # or the full suite:
  .venv\Scripts\python.exe -m pytest -q --tb=line -p no:cacheprovider
  ```
- **Code style:** Black‑formatted, isort imports, flake8 linting (config in `pyproject.toml` if present).  
- **Contributing:** Fork the repo, create a feature branch, run `pytest` to verify, then submit a pull request. Follow the existing commit message convention (`feat:`, `fix:`, `docs:`, `refactor:`).  
- **Environment:** Use `.env.example` as a template; never commit real secrets. Use `APP_ENV=development` for local, `APP_ENV=production` for deployed instances.

---

## License

This project is licensed under the **GNU General Public License v3.0** – see the `LICENSE` file for full text.

---

*Generated with the QSPARK project in mind – all code, docs, and assets are open‑source and intended for community improvement.*

- **Deployment guide:** `docs/deployment_guide.md` – how to build, package and run QSPARK in Docker, transfer the image to the training VM, and start it on the allotted port (VM loopback `127.0.0.1:8111` → container `8080`).

### Where it runs live

QSPARK is deployed on VM `152.67.22.172` (user `opc`) as container `qspark`, bound to the VM's own interface IP `10.0.0.121:8111` (`-p 10.0.0.121:8111:8080`). The company address `152.67.22.172` is OCI 1:1 NAT to `10.0.0.121`, so the live URL is:

```
http://152.67.22.172:8111
```

The container listens on the VM's IP, not loopback, so it answers on the VM and through its public NAT address from any machine. `127.0.0.1` (loopback) and `0.0.0.0` (all interfaces) mappings are for local runs only; on the VM bind to the VM IP.
# QSPARK ZAP GUI Security Testing Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run a low-risk assessment with the already-running OWASP ZAP 2.17.0 desktop GUI against the live QSPARK app at `http://127.0.0.1:5000`, covering the public surface and all three roles with passive and manual-safe checks only, and record only findings actually observed.

**Architecture:** Proxy a browser through the ZAP desktop MITM proxy, explore each role so ZAP passively observes real traffic, run a spider-only baseline-equivalent scan for the unauthenticated surface, then do targeted manual request manipulation. No active scan against the live Oracle schema; ZAP runs in Protected mode with write endpoints excluded. Artifacts go to `reports/zap/`; results go to `documents/markdown/test-results.md`.

**Tech Stack:** already-running OWASP ZAP desktop 2.17.0 with system Java 21.0.12.1 (no install performed), Chrome/Firefox launched from ZAP Quick Start, QSPARK Flask app on `127.0.0.1:5000`, Jinja2/JSON APIs with session cookies and Flask-WTF CSRF.

**Spec:** `documents/markdown/project-spec.md`, `documents/markdown/technical-spec.md`, `AGENTS.md`; ZAP facts verified at zaproxy.org and GitHub on 30 Nov 2026.

## Global Constraints

- ZAP: latest stable is **2.17.1**, but the user explicitly declined a download. Use the already-installed, already-running **2.17.0** desktop (`javaw.exe -classpath zap-2.17.0.jar org.zaproxy.zap.ZAP`) with system Java **21.0.12.1**. The 2.17.1 security fix concerns the JRE bundled with macOS releases; this Windows install uses the patched system JRE. Record this as an accepted deviation.
- Target: `http://127.0.0.1:5000` (verified live: `/login` returns the QSPARK sign-in page, system status Online).
- Never run destructive or active scans against the live Oracle `NOV_2026_BATCH` schema; use a disposable instance or exclude all state-changing URLs.
- CSRF is mandatory: every `POST/PUT/PATCH/DELETE` requires `X-CSRFToken`; missing token must return HTTP 400 with `csrf: true`.
- Roles: CUSTOMER, ADMIN, SUPER_ADMIN. Credentials must be supplied by the user at execution time; never invent, store or commit them.
- Do not log passwords, hashes, secrets, session cookies or full request bodies into reports.
- Reports are evidence only: record commands/clicks, timestamps, alert IDs and actual results. Do not claim a pass that was not run.
- No Docker on this machine, so the official `zap-baseline.py` container script is unavailable; use the GUI baseline-equivalent (spider + passive scan, no attacks) described below.

## Review Focus

- **Missing CSRF token on a state-changing request** → must be rejected with 400 `csrf: true`; pinned in Task 5 with a Request Editor resend with the `X-CSRFToken` header removed.
- **Role escalation on a privileged API/page** → CUSTOMER request to ADMIN/SUPER_ADMIN route must return 403; pinned in Task 5 with a proxied browser request using the customer session.
- **Object-ID tampering on another user's booking/user record** → must return 403/404 and must not disclose another customer's data; pinned in Task 5 by changing IDs in the Request Editor.
- **Financial mutation by an automated scan** → write endpoints excluded from active scan and no active scan run against the live schema; pinned in Task 0's safety gate and Task 3's scope exclusions.
- **Security header and disclosure regressions** → `X-Content-Type-Options`, `X-Frame-Options: DENY`, Referrer-Policy, Permissions-Policy, HttpOnly cookie, no stack traces; pinned in Task 4 by reading the baseline alerts and a verbose error request.
- **Large payload / input validation** → request over `MAX_CONTENT_LENGTH` must return 413; pinned in Task 5 with an oversized JSON body.

---

### Task 0: Safety gate and preconditions

**Files:**
- Modify: `documents/markdown/test-results.md` (append the actual preconditions and outcome only after checking)

**Interfaces:**
- Consumes: running app at `http://127.0.0.1:5000`; user-supplied credentials for three roles.
- Produces: written confirmation that the target is disposable or that only passive/manual-safe testing will proceed.

- [ ] **Step 1: Confirm the target instance**

Open `http://127.0.0.1:5000/login` in the browser. Expected: QSPARK sign-in page and "System status: Online". User confirmed on 30 Nov 2026 that this instance is connected to the **live Oracle schema**; therefore do not run any active scan, no spider that submits forms, and no request that mutates bookings, wallets, floors, slots, system status or page-access. Continue with passive observation and manual safe checks only.

- [ ] **Step 2: Confirm ZAP version and Java**

Confirm the running ZAP instance without downloading anything:

```powershell
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'zaproxy.zap.ZAP' } | Select-Object ProcessId,Name,CommandLine
java -version
```

Expected: `javaw.exe` with `-classpath "zap-2.17.0.jar" org.zaproxy.zap.ZAP`, and Java 21.0.12.1 (meets Java 17+). Do not install 2.17.1 — the user declined the download.

- [ ] **Step 3: Record preconditions**

Append to `documents/markdown/test-results.md`: date, app URL, target schema status (live Oracle schema — active scan prohibited), ZAP version observed (2.17.0, no upgrade), Java version, and the three role usernames (usernames only, never passwords).

### Task 1: ZAP desktop setup

**Files:**
- No repository files. ZAP settings are local to the desktop app.

**Interfaces:**
- Consumes: already-running ZAP 2.17.0 desktop; app URL from Task 0.
- Produces: ZAP proxy at `127.0.0.1:8080`, browser sessions routed through ZAP, session file stored outside the repo at `C:\Users\PawanSimha\AppData\Local\Temp\opencode\zap-qspark.session`.

- [ ] **Step 1: Start a clean session**

In the already-running ZAP desktop, choose File → New Session and save it to the temp path above. Do not close the user's current ZAP window. Expected: empty Sites tree.

- [ ] **Step 2: Set the proxy**

Tools → Options → Proxy: address `127.0.0.1`, port `8080`. Expected: proxy enabled and no intercept on requests.

- [ ] **Step 3: Launch a proxied browser**

In the Quick Start tab, launch Chrome or Firefox with a new ZAP profile and open `http://127.0.0.1:5000`. Expected: the landing/sign-in page appears in the browser and requests appear under Sites/History in ZAP.

- [ ] **Step 4: Define scope and mode**

Create a context with include regex `^http://127\.0\.0\.1:5000/.*`. Add global exclusions for active scanning: `/logout`, `/api/bookings/hold`, `/api/bookings/confirm`, `/api/bookings/cancel`, `/api/bookings/.*/cancel`, `/api/qr/scan`, `/api/admin/users`, `/api/admin/wallet`, `/api/super-admin/.*`, `/api/system/.*`, and any `DELETE`/`PATCH` path. Set ZAP mode to Protected. Expected: out-of-scope URLs show as excluded; active scan cannot target excluded URLs.

### Task 2: Unauthenticated baseline-equivalent scan

**Files:**
- Create: `reports/zap/qspark-baseline-2026-11-30.json`
- Create: `reports/zap/qspark-baseline-2026-11-30.html`

**Interfaces:**
- Consumes: scope from Task 1.
- Produces: baseline report with passive alerts only.

- [ ] **Step 1: Spider the public pages**

Right-click the site → Spider, with "Use AJAX Spider" unchecked and no form submission. Expected: `/landing`, `/login`, static assets and redirects are listed in Sites.

- [ ] **Step 2: Let passive scan finish**

Wait until the Passive Scan progress reaches 100%. Expected: alert count stabilises.

- [ ] **Step 3: Generate the report**

Report → Generate Report → JSON and HTML, save both to `reports/zap/` with the names above. Expected: files exist and contain alert IDs and URLs. No active scan was run.

- [ ] **Step 4: Triage the baseline alerts**

For each alert, record ID, name, URL, and disposition (`confirmed`, `false positive`, `accepted dev-only`, `needs fix`) in `documents/markdown/test-results.md`. Expected: header and cookie alerts from Review Focus are explicitly triaged; a warning on `Secure` cookie over local HTTP is accepted as dev-only with a reason.

### Task 3: Authenticated exploration for all three roles

**Files:**
- Modify: `documents/markdown/test-results.md` (append flows actually explored)

**Interfaces:**
- Consumes: credentials supplied by user; proxied browser from Task 1.
- Produces: ZAP Sites tree containing authenticated pages and APIs for CUSTOMER, ADMIN, SUPER_ADMIN.

- [ ] **Step 1: Explore CUSTOMER**

Sign in as CUSTOMER through the proxied browser. Visit dashboard, booking wizard steps, My bookings, wallet ledger and profile. Submit only reads and safe form validation; do not confirm a real booking unless the user explicitly authorises a test booking on a disposable schema. Expected: pages load, APIs appear in ZAP history, and no `pageerror`/console errors are visible in the browser.

- [ ] **Step 2: Explore ADMIN**

Sign in as ADMIN. Visit operations dashboard, customer search, floor/slot view, all bookings, QR gate page (manual reference form only — no camera), analytics and configuration. Expected: admin APIs appear in ZAP history with 200 responses.

- [ ] **Step 3: Explore SUPER_ADMIN**

Sign in as SUPER_ADMIN. Visit overview, admin management, users/wallets, infrastructure, analytics, report downloads, DB table viewer and System page. Do not toggle system status, write backend or deactivate records. Expected: super-admin APIs appear in ZAP history with 200 responses.

- [ ] **Step 4: Check session and CSRF artefacts in history**

Inspect a few state-changing requests from the history and confirm each carries `X-CSRFToken` and `Cookie: session=...; HttpOnly`. Expected: token present on every non-GET; cookie not readable by JavaScript in browser devtools.

### Task 4: Targeted manual checks with ZAP tools

**Files:**
- Modify: `documents/markdown/test-results.md` (append one result line per check)

**Interfaces:**
- Consumes: authenticated history entries from Task 3.
- Produces: pass/fail evidence for each Review Focus item.

- [ ] **Step 1: CSRF rejection**

Pick a non-GET request from history, open Request Editor, remove `X-CSRFToken`, resend. Expected: HTTP 400 with `csrf: true`.

- [ ] **Step 2: Role enforcement**

Using the CUSTOMER session, navigate directly to an ADMIN page and send a captured ADMIN API request from the customer context. Expected: 403 (not 200).

- [ ] **Step 3: ID tampering**

In a captured bookings/users request, change an ID to another user's ID and resend. Expected: 403/404 with no other customer's personal data in the response.

- [ ] **Step 4: Error disclosure and input handling**

Send a clearly invalid ID and a search value containing `<script>alert(1)</script>` and `' OR 1=1--`. Expected: no stack trace or SQL text in the response; script text is escaped when rendered.

- [ ] **Step 5: Request size limit**

Send a JSON body larger than 1 MiB to a JSON API endpoint. Expected: HTTP 413.

- [ ] **Step 6: Record results**

Append each check with request URL, status code and observed body snippet (no secrets) to `documents/markdown/test-results.md`.

### Task 5: Close out

**Files:**
- Modify: `documents/markdown/open-questions.md` if a material behaviour is unresolved.
- Modify: `documents/markdown/test-results.md` (final summary).

**Interfaces:**
- Consumes: Task 2–4 evidence.
- Produces: an accurate summary and a list of confirmed findings with severity.

- [ ] **Step 1: Summarise findings**

Append a summary to `documents/markdown/test-results.md`: scans run (baseline-equivalent only), pages/roles explored, checks performed, alert counts by risk, and confirmed issues with severity.

- [ ] **Step 2: Record unverified areas**

Record that no active scan was run against live data, no ZAP upgrade was performed (user declined the download; 2.17.0 was used), the official Docker baseline script was not run (Docker absent), and camera QR decoding and real mobile/Safari were not part of this assessment.

- [ ] **Step 3: Commit evidence**

```bash
git add documents/markdown/test-results.md reports/zap/qspark-baseline-2026-11-30.json reports/zap/qspark-baseline-2026-11-30.html
git commit -m "test: record ZAP GUI baseline and manual security checks"
```

Do not commit the ZAP session file or any file containing cookies/tokens/passwords.

## Self-Review Notes

- Spec coverage: CSRF, roles, financial safety, headers, disclosure, request size, QR/manual fallback and reporting are each assigned a task.
- Proportion: this plan is intentionally shorter than the combined specs; it decides tool versions, URLs, scope exclusions, artifact names and exact expected responses without transcribing ZAP clicks beyond what is ambiguous.
- Known limitation: GUI-first baseline is not repeatable and does not find vulnerabilities that require active scanning; that trade-off was explicitly accepted by the user.

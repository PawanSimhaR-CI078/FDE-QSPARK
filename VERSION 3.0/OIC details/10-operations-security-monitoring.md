# Operations, security and monitoring — how teams actually run OIC

Research date: 2026-11-20. All facts from Oracle Integration 3 docs (see `08-source-links.md`).

## 1. Activation and tracing (what everyone gets wrong)

Activate = publish the design to runtime so it can receive messages. You can activate a single integration inside a project.

| Tracing level | What is logged | Retention | Use for QSPARK? |
|---|---|---|---|
| Production | All actions except loops and invoke/logger actions inside loops | 32 days | **Yes — use this.** |
| Audit | Production + raw wire payloads of triggers and invokes | 8 days | No: payloads may contain personal/payment data. |
| Debug (Not recommended) | Everything + all loop payloads/actions | 24 hours, then auto-reset to Production | No: Oracle explicitly warns of performance and security risk. |

Tracing level has **no impact on billing**. Audit/Debug viewing of payloads writes an audit-log entry with time, user name and message.

Other activation options relevant to our REST triggers:
- **Allow to run again** — enables replay of an instance. REST Adapter and AS2 Adapter triggers only.
- **Enable payload validation** — validates inbound JSON syntax (duplicate keys) at runtime. Use it.
- A failed activation shows status `Failed`; open the detail icon for the error.

Instance limit: **800 active integrations per instance** (active + activation-in-progress). Warning at 90%; at the limit the Activate button is disabled. We plan 6 — no issue.

## 2. Versioning and zero-downtime releases

Version format: `xx.yy.zzzz` (major `.` minor).

- Activating a **minor** bump (`1.0.0` → `1.0.1`) auto-deactivates the old version for new traffic, but all running/failed instances of `1.0.0` finish. New requests go to `1.0.1`. No termination, no downtime.
- Activating a **major** bump (`1.0.0` → `2.0.0`) keeps both versions active at the same time.
- Do not import, overwrite or delete an integration while its instances are running. Use **Hard Deactivation** only if you must.
- To modify an active integration, deactivate it first, or create a draft/new version.
- Creating a new version deletes the old version's monitoring data and redeploys back-end artifacts; existing instance history/logs are not deleted.

QSPARK rule: ship `1.0.0`; use minor bumps for fixes, major bumps only for breaking endpoint changes.

## 3. Tracking and observability (the daily workflow)

1. Assign **business identifiers** in the trigger before activation (needed for every multi-operation pick trigger anyway).
2. `Projects → <project> → Observe → Instances` — status graph, filter by status/business identifier.
3. Hover a row → `View Details` for the activity stream; `Download` logs (includes the OCI OCID).
4. `Errors` page → click a business identifier of a failed instance → the integration canvas opens at the failing step.
5. `Chart View` shows timelines; `View Child Instances` shows child flows invoked by a parent.
6. Run/test from `Actions → Run` on a REST-triggered integration; configure payload and track the resulting instance.

Suggested QSPARK business identifiers: `actor_id`, `booking_ref`, `operation` (the REST operation name). This lets us find a specific write without reading every payload.

## 4. Flask → OIC authentication

Default: every REST-trigger integration is protected by **HTTP Basic and OAuth token-based authentication**. The caller needs the **ServiceInvoker** role in the identity domain.

| Method | Oracle's stance | Fit for QSPARK |
|---|---|---|
| HTTP Basic | Easy but "least secure"; not recommended | No |
| OAuth **JWT user assertion** | **Recommended** for programmatic invocation without user intervention | Best fit |
| OAuth **client credentials** | Confidential client, no user context | Acceptable second choice |
| OAuth authorization code | Browser/end-user consent flow | No (no human in Flask→OIC hop) |
| OAuth ROPC | Not recommended | No |

Setup owner: OCI tenant/domain administrator. Create a confidential client application in OCI IAM, assign scopes and the `ServiceInvoker` role, then create the REST connection and configure it to expose the integration as a REST API.

QSPARK rules:
- Flask uses a **service account** via JWT user assertion or client credentials, with token from env/vault — never a file in the repo.
- `X-QSPARK-Actor-Id` is **data** used by the DB wrapper to derive role; it is **not** an auth credential.
- Never accept a caller-supplied role header.
- Rotate the service account like any other secret; deactivate dependent integrations before rotating connection credentials.

## 5. Limits and payload gotchas

| Limit / behaviour | Source note |
|---|---|
| Oracle Integration Messaging message size: **10 MB** | Service Limits, `Component: Integrations` |
| Structured JSON/XML over the REST Adapter limit → **HTTP 413 Request Entity Too Large** | REST Adapter docs |
| JSON string field > 20 MB → `ORABPEL-15235 Translation Failure` | REST Adapter troubleshooting |
| 800 active integrations per instance | Activate an Integration |
| 200 integrations per project | Projects docs |
| 11 operations per multi-resource REST trigger | REST Adapter trigger docs |

The Oracle Service Limits page renders its tables with JavaScript; verify exact tenancy values in the console rather than relying on a static scrape.

## 6. Practical development loop (how people work on OIC)

1. Create project → create integrations inside it.
2. Create connections with correct roles (Trigger / Invoke); share if reused across projects.
3. Design canvas: trigger → mapper/assign → invoke; add Switch/For-each/Scope only where needed.
4. Add business identifiers and global fault handling.
5. Save → validate → activate with **Production** tracing.
6. Use `Actions → Run` (or curl the endpoint) to create a test instance; inspect activity stream.
7. Fix via deactivate + draft/new version; promote dev→test→prod by `.CAR` project export/import and reconfigure connection secrets in each environment.
8. Monitor `Observe → Errors`; replay only if "Allow to run again" was enabled.

For QSPARK steps 1–3 and 5 are done by you in the console; the repo side (wrappers, Flask client, docs, parity tests) is generated here after endpoint URLs are known.

## Sources added for this file

- Activate an Integration: https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/activate-integration.html
- Track Instances in a Project: https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/track-instances-project.html
- Authenticate Requests for Invoking OIC Flows: https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/authenticate-requests-invoking-oic-integration-flows.html
- Protect an Integration's REST Endpoint with OAuth: https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/protect-integrations-rest-endpoint-oauth.html
- Service Limits: https://docs.oracle.com/en/cloud/paas/application-integration/oracle-integration-oci/service-limits.html
- Create a Draft Version: https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/create-draft-integration.html

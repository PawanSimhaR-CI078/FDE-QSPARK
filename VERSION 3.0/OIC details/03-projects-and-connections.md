# Projects and connections

## One OIC project for QSPARK

Project name (created 2026-11-20): **`QSPARK Management System`**

Naming rules: English letters, numbers, underscores and dashes. Do not use `-BA-` or `_BA_` (reserved for accelerator projects).

Create path: **Projects → Add → Create → New project → Choose → Name / Identifier / Keywords / Description → Create**. A new project page then lets you add integrations, connections, lookups and JavaScript libraries.

Import/export: a project can be exported as a `.CAR` file and imported into another environment. Imported project connections omit environment-specific sensitive data and must be reconfigured.

## Connections in a project

- Add them under **Connections → Add** inside the project.
- Role must match usage: a REST connection created only as Trigger cannot be dragged into an Invoke slot, and vice versa.
- A connection can be used in one or many integrations.
- **Share with other projects** makes a connection publicly available; other projects create a local connection that references it.
- If a shared connection changes, integrations using local references must be reactivated.

## QSPARK connection inventory — 2026-11-20

| OIC name | Role | Adapter | Current state | Action |
|---|---|---|---|---|
| `Qspark Database` | Trigger + Invoke (we use Invoke only) | Oracle Autonomous AI Transaction Processing (ATP), wallet + password | **Created inside `QSPARK Management System`, test passed** | Use for all write stored-procedure invokes. |
| `QSPARK WRITE TRIGGER` | Trigger | REST | **Created inside project** | Trigger for all 8 integrations. |
| `QSPARK ORDS` | Invoke | REST | **Created inside project, test passed** | `QSPARK_SLOTS_READ_V1` calls the ORDS slot-availability GET through it. |

Final count is **3 connections, all created**. `QSPARK ORDS` details: REST Invoke, Base URI `https://ga97be9115f23e9-moviestreamworkshop.adb.ap-mumbai-1.oraclecloudapps.com/ords/nov_2026_batch/qsparking/api/v3/`, security **Basic Authentication**, username `NOV_2026_BATCH`. (`moviestreamworkshop_high` is the wallet service name, not a user.) The resource path, e.g. `api/admin/master/floors`, is set per integration operation, not on the connection. Standalone `QSPARK GET TRIGGER` stays untouched; Flask still calls ORDS directly for every other GET. No email/notification connection exists.

## ATP connection details that matter

- Direct connectivity uses **JDBC Over SSL** with an uploaded wallet and wallet password.
- Host/service name are configured in Properties; the service name must match the `tnsnames.ora` entry inside the wallet. Use the low-profile service name.
- JDBC Basic Authentication is only for TCP-capable databases.
- When the wallet is rotated or credentials change, deactivate integrations using the connection, update it, then reactivate.

## Project/integration portability

When moving standalone integrations into a project, select **Keep Current URL** to retain the existing global endpoint while the new project endpoint is created. Later, **Configure activation → Retain origin endpoint** can be disabled to switch clients to the project URL. QSPARK is new here, so start in the project and use the project endpoint URL directly.

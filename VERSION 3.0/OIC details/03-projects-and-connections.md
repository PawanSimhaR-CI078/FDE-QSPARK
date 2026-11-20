# Projects and connections

## One OIC project for QSPARK

Suggested name: `QSPARK_V3`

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
| `QSPARK DATABASE` | Invoke | Oracle Autonomous AI Transaction Processing (ATP), wallet + password | Configured, unused | Move/copy into `QSPARK_V3`; use for all write invokes. |
| `QSPARK GET TRIGGER` | Trigger | REST | Configured, empty | Rename/repurpose to `QSPARK WRITE TRIGGER`; use as the REST trigger for all 6 write integrations. If rename is not possible, create `QSPARK WRITE TRIGGER` and delete the unused GET one later. |

No third connection is required for the CTO plan. If Flask must call ORDS for GETs, it does so directly; OIC needs no ORDS invoke connection.

## ATP connection details that matter

- Direct connectivity uses **JDBC Over SSL** with an uploaded wallet and wallet password.
- Host/service name are configured in Properties; the service name must match the `tnsnames.ora` entry inside the wallet. Use the low-profile service name.
- JDBC Basic Authentication is only for TCP-capable databases.
- When the wallet is rotated or credentials change, deactivate integrations using the connection, update it, then reactivate.

## Project/integration portability

When moving standalone integrations into a project, select **Keep Current URL** to retain the existing global endpoint while the new project endpoint is created. Later, **Configure activation → Retain origin endpoint** can be disabled to switch clients to the project URL. QSPARK is new here, so start in the project and use the project endpoint URL directly.

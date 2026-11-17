---
name: ords-plsql-guard
description: Lint and fix Oracle ORDS SQL/PLSQL handler files (08b/08c) to prevent HTTP 555/502 runtime errors safely in a shared-schema team environment.
---

# ORDS Handler & Shared-Schema Safety Rules

## 1. Shared Schema Coordination (18-Student Rule)
- NEVER execute SQL directly against the live database via terminal, SQLcl, or MCP.
- NEVER alter shared table DDL, sequences, or global database privileges.
- Always make edits **idempotent** at the individual `ORDS.DEFINE_HANDLER` / `ORDS.DEFINE_TEMPLATE` block level so the team lead can execute only the patched handler blocks without re-running full migrations.

## 2. Mandatory Oracle ORDS SQL/PLSQL Syntax & Runtime Linter
Before finalizing any change in `oracle/08b_ords_reads.sql` or `oracle/08c_ords_writes.sql`, verify every handler against these exact HTTP 555 / 502 failure triggers:
- **No Precision in CAST:** Never write `CAST(x AS TIMESTAMP(0))` or `CAST(x AS TIMESTAMP(n))`. Always use `CAST(x AS TIMESTAMP)`.
- **Valid EXTRACT Types:** Never call `EXTRACT(HOUR FROM ...)` on a `DATE` type (causes `ORA-30076`). Ensure the argument is a `TIMESTAMP` (do not cast a timestamp to `DATE` before extracting `HOUR`).
- **Balanced Parentheses:** Verify exact opening/closing parenthesis counts on all `JSON_OBJECT`, `JSON_ARRAYAGG`, `RETURNING CLOB` scalar subqueries, and inline views with `ORDER BY`.
- **Null-Safe JSON Aggregation (Prevents 502 on Empty Sets):** Any `JSON_ARRAYAGG(...)` over a `LEFT JOIN` or potentially empty result set MUST be wrapped with `COALESCE(JSON_ARRAYAGG(... RETURNING CLOB), TO_CLOB('[]'))` (or equivalent string fallback) so empty sets return valid JSON `[]` instead of `NULL`.
- **Safe Session User Lookups (`NO_DATA_FOUND`):** Any endpoint filtering by `:actor_user_id` (such as `/my` or `/me` routes) must handle missing rows in `qspark_users` gracefully (returning an empty JSON array `[]` or clean HTTP `401`/`404` status via `:status := ...`) rather than letting an unhandled exception trigger ORDS HTTP 555 -> Proxy HTTP 502.

## 3. Security & Error Surfacing Rules
- NEVER trust client-supplied `:actor_role` query parameters. Always derive roles from `qspark_users` using `:actor_user_id`.
- Ensure the backend proxy (`ords_response`) surfaces ORDS `555`/`5xx` responses as JSON `502` errors and never masks HTML error pages as `HTTP 200`.
# Oracle Autonomous AI Transaction Processing (ATP) Adapter

## Purpose

Direct wallet-based connectivity from OIC to Oracle Autonomous Database. QSPARK uses it for all write integrations.

## Connection setup

1. Create connection with role **Invoke**.
2. Properties: host and database service name. Use the low-profile service name from the wallet. It must match the `tnsnames.ora` entry.
3. Security: use **JDBC Over SSL** for wallet connectivity; upload wallet ZIP and enter wallet password; enter the database schema user and password.
4. Test the connection.
5. If wallet/credentials change, deactivate dependent integrations first, update, then reactivate.

## Operation types on the Basic Information page

- Invoke a Stored Procedure
- Run a SQL Statement
- Perform an Operation On a Table (Insert, Update, Insert or Update/Merge, Select)
- Select AI for SQL
- AI Vector Search
- Perform Hybrid Index Operation
- Perform Bulk Data Import Operation

For QSPARK choose **Invoke a Stored Procedure**. Do not expose tables directly to OIC.

## Stored procedure rules

- Adapter inputs/outputs are derived from IN / OUT / IN OUT parameters.
- IN parameter becomes the request; OUT parameter becomes the response.
- Procedures with no parameters are not listed in the wizard for 18c+ — add a dummy IN parameter or use a wrapper with one.
- Boolean and `%rowtype` IN/OUT parameters are not supported; wrap them.
- BLOB values are returned as `base64Binary` in XML and may need `decodeBase64` in mapping.
- For JSON, use a wrapper with `p_json OUT CLOB`. If the wizard needs a parameter, define `p_dummy IN NUMBER DEFAULT 0`.

## SQL caveats from Oracle docs

- Update, Concat and Merge with values supplied to an inbound invocation do not work reliably in raw SQL; do the concatenation in the mapper and pass the final value.
- `IN` and `BETWEEN` operators are not supported with bind parameters. Use `>` and `<` instead.

## QSPARK wrapper contract

Package: `QSPARK_OIC_WRITE`

Pattern:

```sql
CREATE OR REPLACE PROCEDURE qspark_oic_write.sp_booking_hold (
  p_dummy     IN  NUMBER DEFAULT 0,
  p_actor_id  IN  NUMBER,
  p_payload   IN  CLOB,
  p_json      OUT CLOB
) IS
BEGIN
  -- role/ownership check from QSPARK_USERS
  -- all booking/wallet/audit writes in one transaction
  -- p_json = success object OR {"code":n,"error":"..."}
END;
/
```

Rules:

1. Never trust a caller-supplied role. Derive it from `p_actor_id`.
2. Keep money, ledger, revenue and audit changes in one DB transaction.
3. Return the same JSON shape as the current ORDS handler: success object, or `{"code":<n>,"error":"..."}`.
4. Generated transaction references need a uuid/microsecond component.
5. Use `CLOB`, not `VARCHAR2`, for potentially large payloads.

## Dynamic invoke connections (26.10)

Oracle 26.10 can override an ATP/AI Database invoke connection at runtime from a payload property or lookup. This allows one integration to target multiple same-application endpoints without several invoke connections in a switch. Not needed for QSPARK today; one `QSPARK DATABASE` connection is enough.

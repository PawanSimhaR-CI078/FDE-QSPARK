# V3 pre-flight backup — 2026-11-19

Baseline tag: `v2.0.0` (commit `0821fff`), pushed to `origin/main`.

Done:
- Git clean, docs synced, counts verified (57 templates / 70 handlers / 18 routines).
- Tag `v2.0.0` created and pushed.

You must run the two database backups below in Oracle (no DB credentials in this repo).

## 1. Data Pump export of NOV_2026_BATCH

Run on the DB host or any client with `expdp` and a TNS alias to the PDB. Replace `<alias>` and `<dir>` with your values:

```powershell
$stamp = Get-Date -Format yyyyMMdd_HHmmss
expdp NOV_2026_BATCH/<password>@<alias> `
  DIRECTORY=<dir> `
  DUMPFILE=QSPARK_v2_$stamp.dmp `
  LOGFILE=QSPARK_v2_$stamp.log `
  SCHEMAS=NOV_2026_BATCH `
  COMPRESSION=ALL
```

Keep the `.dmp` and `.log` outside the repo. If ATP/Autonomous DB hides `DATA_PUMP_DIR`, use the cloud console backup or RMAN instead.

## 2. ORDS metadata backup

The authoritative ORDS source is the tagged `oracle/08a`–`08e` scripts in `v2.0.0` — re-running them as a set restores all 57 templates / 70 handlers. To also capture the **live** handler definitions for comparison, run in SQL Developer as `NOV_2026_BATCH`:

```sql
SELECT m.name AS module, m.uri_prefix, t.uri_template, h.method, h.source_type,
       DBMS_LOB.SUBSTR(h.source, 4000, 1) AS source_head
FROM   user_ords_modules m
JOIN   user_ords_handlers h   ON h.module_id = m.id
JOIN   user_ords_templates t  ON t.id = h.template_id
WHERE  m.name = 'qsparking.api.v3'
ORDER  BY t.uri_template, h.method;
```

Export the result grid to CSV and store it next to the `.dmp`.

## Verify before starting V3

- Tag `v2.0.0` exists on `origin`.
- Dump file + log exist and the log has no `ORA-` errors.
- ORDS CSV has 70 rows.

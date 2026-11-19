# V3 pre-flight backup — 2026-11-19

Baseline tag: `v2.0.0` (commit `0821fff`), pushed to `origin/main`.

Done:
- Git docs synced, counts verified (57 templates / 70 handlers / 18 routines).
- Tag `v2.0.0` created and pushed.
- QSPARK-only Data Pump export completed via `DBMS_DATAPUMP`; job status `COMPLETED`. Files are in `DATA_PUMP_DIR` as `QSPARK_v2_<stamp>.dmp` and `.log`.
- ORDS metadata CSV captured from the live module: **70 rows selected**.

Do **not** run whole-schema `expdp ... SCHEMAS=NOV_2026_BATCH`; the schema is shared and contains non-QSPARK objects. The export below filters to `QSPARK%`, which covers all 11 tables, their indexes, the package, standalone routines and the view.

## 1. QSPARK-only Data Pump export (reference)

Run in SQL Developer as `NOV_2026_BATCH` if the export ever needs repeating. Do not paste `expdp` into a SQL worksheet — it is an OS command and fails with `SP2-0044`.

```sql
SET SERVEROUTPUT ON
DECLARE
  h  NUMBER;
  st VARCHAR2(200);
  ts VARCHAR2(20) := TO_CHAR(SYSTIMESTAMP, 'YYYYMMDD_HH24MISS');
BEGIN
  h := DBMS_DATAPUMP.OPEN(
         operation => 'EXPORT',
         job_mode  => 'SCHEMA',
         job_name  => 'QSPARK_V2_' || ts);

  DBMS_DATAPUMP.ADD_FILE(
         handle    => h,
         filename  => 'QSPARK_v2_' || ts || '.dmp',
         directory => 'DATA_PUMP_DIR');

  DBMS_DATAPUMP.ADD_FILE(
         handle    => h,
         filename  => 'QSPARK_v2_' || ts || '.log',
         directory => 'DATA_PUMP_DIR',
         filetype  => DBMS_DATAPUMP.KU$_FILE_TYPE_LOG_FILE);

  DBMS_DATAPUMP.METADATA_FILTER(
         handle => h,
         name   => 'SCHEMA_EXPR',
         value  => '= ''NOV_2026_BATCH''');

  DBMS_DATAPUMP.METADATA_FILTER(
         handle => h,
         name   => 'NAME_EXPR',
         value  => 'LIKE ''QSPARK%''');

  DBMS_DATAPUMP.START_JOB(h);
  DBMS_DATAPUMP.WAIT_FOR_JOB(h, st);
  DBMS_OUTPUT.PUT_LINE('Job status: ' || st);
END;
/
```

Observed directory path in this DB: `/u03/dbfs/0FFD4A6C5F473089E0632D10000A172F/data/dpdump`. Copy the `.dmp` and `.log` outside the repo.

## 2. ORDS metadata backup

The authoritative ORDS source is the tagged `oracle/08a`–`08e` scripts in `v2.0.0` — re-running them as a set restores all 57 templates / 70 handlers. To capture the **live** handler definitions for comparison, run in SQL Developer as `NOV_2026_BATCH`:

```sql
SELECT m.name AS module, m.uri_prefix, t.uri_template, h.method, h.source_type,
       DBMS_LOB.SUBSTR(h.source, 4000, 1) AS source_head
FROM   user_ords_modules m
JOIN   user_ords_templates t  ON t.module_id = m.id
JOIN   user_ords_handlers h   ON h.template_id = t.id
WHERE  m.name = 'qsparking.api.v3'
ORDER  BY t.uri_template, h.method;
```

`user_ords_handlers` has no `STATUS`, `SOURCE_HEAD` or `MODULE_ID` column; join handlers through `t.id`. Export the result grid to CSV and store it next to the `.dmp`.

## Verify before starting V3

- Tag `v2.0.0` exists on `origin`.
- Dump file + log exist and the log has no `ORA-` errors.
- ORDS CSV has 70 rows.
- Object filter covers the baseline: 11 tables, 20 indexes, 1 package, 18 standalone routines, 1 view.

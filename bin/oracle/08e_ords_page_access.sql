-- QSPARK page-visibility RBAC (run in SQL Developer as the schema that owns qsparking.api.v3).
--
-- Adds two handlers on the existing module:
--   GET   api/system/page-access   Super Admin read of every stored PAGE_ACCESS.* row
--   PATCH api/system/page-access   Super Admin write: {"changes":[{"page_key":..,"role":..,"enabled":"ON|OFF"}]}
--
-- Storage: QSPARK_SYSTEM_SETTINGS rows named PAGE_ACCESS.<page_key>.<ROLE>.
--          A missing row means ON, so the feature ships inert.
--
-- Security: ?actor_role= is never trusted. The caller's role is re-read from
--           QSPARK_USERS, so a spoofed query param cannot write the matrix.
--
-- Safe to re-run: DEFINE_TEMPLATE/DEFINE_HANDLER replace in place.

SET DEFINE OFF
SET SERVEROUTPUT ON

BEGIN
  qspark_tpl('api/system/page-access');
  COMMIT;
END;
/

-- ---------------------------------------------------------------------------
-- GET: stored rows only. The client defaults a missing pair to ON.
--
-- Any authenticated user may read this: every role needs the matrix to render
-- its own sidebar. It exposes only which pages are disabled, which the reader
-- can already infer from their own navigation. Writes stay Super Admin only.
-- ---------------------------------------------------------------------------
BEGIN
  qspark_h('api/system/page-access', 'GET', q'!
DECLARE
  v CLOB;
  v_uid NUMBER := qspark_num(:actor_user_id);
  v_cnt NUMBER;
BEGIN
  IF v_uid IS NULL THEN qspark_err(401, 'Authentication required'); RETURN; END IF;
  SELECT COUNT(*) INTO v_cnt FROM qspark_users
   WHERE user_id = v_uid AND account_status = 'ACTIVE';
  IF v_cnt = 0 THEN qspark_err(401, 'Authentication required'); RETURN; END IF;

  SELECT JSON_ARRAYAGG(
           JSON_OBJECT(
             'page_key'   VALUE REGEXP_SUBSTR(s.setting_key, '[^.]+', 1, 2),
             'role'       VALUE REGEXP_SUBSTR(s.setting_key, '[^.]+', 1, 3),
             'enabled'    VALUE s.setting_value,
             'updated_at' VALUE TO_CHAR(s.updated_at, 'YYYY-MM-DD"T"HH24:MI:SS'),
             'updated_by' VALUE NVL(u.full_name, 'System')
           ))
    INTO v
    FROM qspark_system_settings s
    LEFT JOIN qspark_users u ON u.user_id = s.updated_by
   WHERE s.setting_key LIKE 'PAGE_ACCESS.%';

  qspark_items(v);
EXCEPTION WHEN OTHERS THEN
  ROLLBACK; qspark_err(500, SQLERRM);
END;!');

  COMMIT;
END;
/

-- ---------------------------------------------------------------------------
-- PATCH: validate the whole batch, apply, audit, commit.
-- Pass 1 validates and stages the request in a PL/SQL map.
-- Pass 2 proves each role keeps at least one enabled page.
-- Pass 3 writes only what changed and audits each change.
-- ---------------------------------------------------------------------------
BEGIN
  qspark_h('api/system/page-access', 'PATCH', q'!
DECLARE
  v_uid    NUMBER := qspark_num(:actor_user_id);
  v_role   VARCHAR2(20);
  v_body   CLOB := :body_text;
  v_i      NUMBER := 0;
  v_n      NUMBER := 0;
  v_pk     VARCHAR2(50);
  v_rl     VARCHAR2(20);
  v_val    VARCHAR2(5);
  v_old    VARCHAR2(5);
  v_cur    VARCHAR2(5);
  v_key    VARCHAR2(120);
  v_cnt    NUMBER;
  TYPE t_pend IS TABLE OF VARCHAR2(5) INDEX BY VARCHAR2(120);
  v_pend   t_pend;
  TYPE t_keys IS TABLE OF VARCHAR2(50);
  v_cust   t_keys := t_keys('dashboard','booking','bookings_my','wallet','profile');
  v_adm    t_keys := t_keys('dashboard','booking','bookings_my','wallet','profile',
                            'admin_dashboard','admin_bookings','admin_qr_scan',
                            'admin_customers','admin_slots','admin_analytics','admin_master');
BEGIN
  IF v_uid IS NULL THEN qspark_err(401, 'Authentication required'); RETURN; END IF;
  BEGIN
    SELECT role INTO v_role FROM qspark_users WHERE user_id = v_uid;
  EXCEPTION WHEN NO_DATA_FOUND THEN qspark_err(401, 'Authentication required'); RETURN;
  END;
  IF v_role <> 'SUPER_ADMIN' THEN qspark_err(403, 'Super Admin only'); RETURN; END IF;

  IF v_body IS NULL OR NOT JSON_EXISTS(v_body, '$.changes[0]') THEN
    qspark_err(400, 'changes array required'); RETURN;
  END IF;

  -- pass 1: validate and stage -------------------------------------------------
  LOOP
    EXIT WHEN v_i > 200;
    EXIT WHEN NOT JSON_EXISTS(v_body, '$.changes[' || v_i || ']');
    v_pk  := JSON_VALUE(v_body, '$.changes[' || v_i || '].page_key');
    v_rl  := UPPER(JSON_VALUE(v_body, '$.changes[' || v_i || '].role'));
    v_val := UPPER(JSON_VALUE(v_body, '$.changes[' || v_i || '].enabled'));

    IF v_pk IS NULL OR v_rl IS NULL THEN
      qspark_err(400, 'page_key and role are required'); RETURN;
    END IF;
    IF v_rl NOT IN ('CUSTOMER', 'ADMIN') THEN
      qspark_err(400, 'role must be CUSTOMER or ADMIN'); RETURN;
    END IF;
    IF v_val NOT IN ('ON', 'OFF') THEN
      qspark_err(400, 'enabled must be ON or OFF'); RETURN;
    END IF;
    IF v_rl = 'CUSTOMER' AND v_pk NOT MEMBER OF v_cust THEN
      qspark_err(400, 'page_key not available to CUSTOMER: ' || v_pk); RETURN;
    END IF;
    IF v_rl = 'ADMIN' AND v_pk NOT MEMBER OF v_adm THEN
      qspark_err(400, 'unknown page_key for ADMIN: ' || v_pk); RETURN;
    END IF;

    v_pend(v_pk || '.' || v_rl) := v_val;
    v_n  := v_n + 1;
    v_i  := v_i + 1;
  END LOOP;

  IF v_n = 0 THEN qspark_err(400, 'changes array required'); RETURN; END IF;

  -- pass 2: each role must keep at least one enabled page -----------------------
  v_cnt := 0;
  FOR i IN 1 .. v_cust.COUNT LOOP
    v_key := v_cust(i) || '.CUSTOMER';
    IF v_pend.EXISTS(v_key) THEN
      v_cur := v_pend(v_key);
    ELSE
      BEGIN
        SELECT setting_value INTO v_cur FROM qspark_system_settings
         WHERE setting_key = 'PAGE_ACCESS.' || v_key;
      EXCEPTION WHEN NO_DATA_FOUND THEN v_cur := 'ON';
      END;
    END IF;
    IF v_cur = 'ON' THEN v_cnt := v_cnt + 1; END IF;
  END LOOP;
  IF v_cnt = 0 THEN
    qspark_err(400, 'CUSTOMER must keep at least one enabled page'); RETURN;
  END IF;

  v_cnt := 0;
  FOR i IN 1 .. v_adm.COUNT LOOP
    v_key := v_adm(i) || '.ADMIN';
    IF v_pend.EXISTS(v_key) THEN
      v_cur := v_pend(v_key);
    ELSE
      BEGIN
        SELECT setting_value INTO v_cur FROM qspark_system_settings
         WHERE setting_key = 'PAGE_ACCESS.' || v_key;
      EXCEPTION WHEN NO_DATA_FOUND THEN v_cur := 'ON';
      END;
    END IF;
    IF v_cur = 'ON' THEN v_cnt := v_cnt + 1; END IF;
  END LOOP;
  IF v_cnt = 0 THEN
    qspark_err(400, 'ADMIN must keep at least one enabled page'); RETURN;
  END IF;

  -- pass 3: apply and audit ----------------------------------------------------
  v_key := v_pend.FIRST;
  WHILE v_key IS NOT NULL LOOP
    v_val := v_pend(v_key);
    BEGIN
      SELECT setting_value INTO v_old FROM qspark_system_settings
       WHERE setting_key = 'PAGE_ACCESS.' || v_key FOR UPDATE;
    EXCEPTION WHEN NO_DATA_FOUND THEN v_old := 'ON';
    END;

    MERGE INTO qspark_system_settings s
    USING (SELECT 'PAGE_ACCESS.' || v_key AS k FROM dual) x
       ON (s.setting_key = x.k)
    WHEN MATCHED THEN
      UPDATE SET setting_value = v_val,
                 updated_by    = v_uid,
                 updated_at    = SYSTIMESTAMP
    WHEN NOT MATCHED THEN
      INSERT (setting_key, setting_value, description, created_by, created_at, updated_by, updated_at)
      VALUES ('PAGE_ACCESS.' || v_key, v_val, 'Page visibility (' || v_key || ')',
              v_uid, SYSTIMESTAMP, v_uid, SYSTIMESTAMP);

    IF v_old <> v_val THEN
      qspark_audit('PAGE_ACCESS_CHANGE', 'system_settings', NULL,
                   'PAGE_ACCESS.' || v_key || '=' || v_old,
                   'PAGE_ACCESS.' || v_key || '=' || v_val, v_uid);
    END IF;

    v_key := v_pend.NEXT(v_key);
  END LOOP;

  COMMIT;
  qspark_json(JSON_OBJECT('updated' VALUE v_n));
EXCEPTION WHEN OTHERS THEN
  ROLLBACK; qspark_err(500, SQLERRM);
END;!');

  COMMIT;
END;
/

PROMPT page-access handlers created.

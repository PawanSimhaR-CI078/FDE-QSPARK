-- QSPARK write-backend selector (run in SQL Developer as the schema that owns qsparking.api.v3).
-- Adds one template with two handlers and one header parameter on the existing module:
--   GET   api/system/super-admin/write-backend
--   PATCH api/system/super-admin/write-backend
-- Safe to re-run: DEFINE_TEMPLATE/DEFINE_HANDLER/DEFINE_PARAMETER replace in place.
-- The GET handler binds X-QSPARK-Internal-Token with ORDS.DEFINE_PARAMETER, never the query string.
-- Re-run after the 2026-11-26 header binding update so Flask can resolve the selector for all roles.

SET DEFINE OFF
SET SERVEROUTPUT ON

-- Seed once. A missing or bad value is treated as ORDS by the handlers and Flask.
INSERT INTO qspark_system_settings (setting_key, setting_value, description)
SELECT 'WRITE_BACKEND', 'ORDS', 'Write backend selector (ORDS|OIC)'
  FROM dual
 WHERE NOT EXISTS (SELECT 1 FROM qspark_system_settings WHERE setting_key = 'WRITE_BACKEND');

BEGIN
  ORDS.DEFINE_TEMPLATE(
    p_module_name => 'qsparking.api.v3',
    p_pattern     => 'api/system/super-admin/write-backend');
END;
/

-- GET: the role is read from QSPARK_USERS; ?actor_role= is never trusted.
BEGIN
  ORDS.DEFINE_HANDLER(
    p_module_name    => 'qsparking.api.v3',
    p_pattern        => 'api/system/super-admin/write-backend',
    p_method         => 'GET',
    p_source_type    => 'plsql/block',
    p_items_per_page => 0,
    p_mimes_allowed  => 'application/json',
    p_source         => q'!
DECLARE
  v_uid NUMBER := qspark_num(:actor_user_id);
  v_role VARCHAR2(20);
  v_val VARCHAR2(500);
  v_tok VARCHAR2(200);
  v_in  VARCHAR2(200) := :internal_token;
BEGIN
  BEGIN
    SELECT setting_value INTO v_tok FROM qspark_system_settings
     WHERE setting_key = 'QSPARK_INTERNAL_TOKEN';
  EXCEPTION WHEN NO_DATA_FOUND THEN v_tok := NULL; END;

  -- Flask resolves the selector for every request, including Customer writes.
  -- A valid shared secret allows that service read; browser calls still use the actor role check.
  IF v_tok IS NULL OR v_in IS NULL OR v_in <> v_tok THEN
    IF v_uid IS NULL THEN qspark_err(401, 'Authentication required'); RETURN; END IF;
    BEGIN
      SELECT role INTO v_role FROM qspark_users
       WHERE user_id = v_uid AND account_status = 'ACTIVE';
    EXCEPTION WHEN NO_DATA_FOUND THEN
      qspark_err(401, 'Authentication required'); RETURN;
    END;
    IF v_role <> 'SUPER_ADMIN' THEN qspark_err(403, 'Forbidden'); RETURN; END IF;
  END IF;

  BEGIN
    SELECT setting_value INTO v_val FROM qspark_system_settings
     WHERE setting_key = 'WRITE_BACKEND';
  EXCEPTION WHEN NO_DATA_FOUND THEN v_val := 'ORDS'; END;
  IF v_val NOT IN ('ORDS', 'OIC') THEN v_val := 'ORDS'; END IF;

  qspark_json(JSON_OBJECT('write_backend' VALUE v_val));
EXCEPTION WHEN OTHERS THEN
  ROLLBACK; qspark_err(500, SQLERRM);
END;!');
END;
/

-- Bind the custom header through ORDS; do not depend on OWA CGI variable naming.
BEGIN
  ORDS.DEFINE_PARAMETER(
    p_module_name        => 'qsparking.api.v3',
    p_pattern            => 'api/system/super-admin/write-backend',
    p_method             => 'GET',
    p_name               => 'X-QSPARK-Internal-Token',
    p_bind_variable_name => 'internal_token',
    p_source_type        => 'HEADER',
    p_param_type         => 'STRING',
    p_access_method      => 'IN');
END;
/

-- PATCH: Super Admin only, value checked before MERGE, audit only on a real change.
BEGIN
  ORDS.DEFINE_HANDLER(
    p_module_name    => 'qsparking.api.v3',
    p_pattern        => 'api/system/super-admin/write-backend',
    p_method         => 'PATCH',
    p_source_type    => 'plsql/block',
    p_items_per_page => 0,
    p_mimes_allowed  => 'application/json',
    p_source         => q'!
DECLARE
  v_uid NUMBER := qspark_num(:actor_user_id);
  v_role VARCHAR2(20);
  v_val VARCHAR2(20) := UPPER(TRIM(JSON_VALUE(:body, '$.write_backend')));
  v_old VARCHAR2(500);
BEGIN
  IF v_uid IS NULL THEN qspark_err(401, 'Authentication required'); RETURN; END IF;
  BEGIN
    SELECT role INTO v_role FROM qspark_users
     WHERE user_id = v_uid AND account_status = 'ACTIVE';
  EXCEPTION WHEN NO_DATA_FOUND THEN
    qspark_err(401, 'Authentication required'); RETURN;
  END;
  IF v_role <> 'SUPER_ADMIN' THEN qspark_err(403, 'Forbidden'); RETURN; END IF;
  IF v_val NOT IN ('ORDS', 'OIC') THEN
    qspark_err(400, 'write_backend must be ORDS or OIC'); RETURN;
  END IF;

  BEGIN
    SELECT setting_value INTO v_old FROM qspark_system_settings
     WHERE setting_key = 'WRITE_BACKEND' FOR UPDATE;
  EXCEPTION WHEN NO_DATA_FOUND THEN v_old := 'ORDS'; END;

  MERGE INTO qspark_system_settings s
  USING (SELECT 'WRITE_BACKEND' AS k FROM dual) x
     ON (s.setting_key = x.k)
  WHEN MATCHED THEN
    UPDATE SET setting_value = v_val,
               updated_by    = v_uid,
               updated_at    = SYSTIMESTAMP
  WHEN NOT MATCHED THEN
    INSERT (setting_key, setting_value, description, created_by, created_at, updated_by, updated_at)
    VALUES ('WRITE_BACKEND', v_val, 'Write backend selector (ORDS|OIC)',
            v_uid, SYSTIMESTAMP, v_uid, SYSTIMESTAMP);

  IF NVL(v_old, 'ORDS') <> v_val THEN
    qspark_audit('WRITE_BACKEND_CHANGE', 'system_settings', NULL, v_old, v_val, v_uid);
  END IF;

  COMMIT;
  qspark_json(JSON_OBJECT('write_backend' VALUE v_val));
EXCEPTION WHEN OTHERS THEN
  ROLLBACK; qspark_err(500, SQLERRM);
END;!');
END;
/

COMMIT;
PROMPT WRITE_BACKEND seed, template and handlers created.

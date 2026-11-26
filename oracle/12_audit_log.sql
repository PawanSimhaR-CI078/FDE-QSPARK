-- QSPARK system-change audit reader (run in SQL Developer as the schema that owns qsparking.api.v3).
-- Adds one template and one GET handler on the existing module:
--   GET api/system/super-admin/audit-log
-- Safe to re-run: DEFINE_TEMPLATE/DEFINE_HANDLER replace in place. No existing handler changes.
-- Read only. Super Admin actor is checked against QSPARK_USERS; ?actor_role= is never trusted.

SET DEFINE OFF
SET SERVEROUTPUT ON

BEGIN
  ORDS.DEFINE_TEMPLATE(
    p_module_name => 'qsparking.api.v3',
    p_pattern     => 'api/system/super-admin/audit-log');
END;
/

BEGIN
  ORDS.DEFINE_HANDLER(
    p_module_name    => 'qsparking.api.v3',
    p_pattern        => 'api/system/super-admin/audit-log',
    p_method         => 'GET',
    p_source_type    => 'plsql/block',
    p_items_per_page => 0,
    p_mimes_allowed  => 'application/json',
    p_source         => q'!
DECLARE
  v_uid NUMBER := qspark_num(:actor_user_id);
  v_role VARCHAR2(20);
  v_items CLOB;
BEGIN
  IF v_uid IS NULL THEN qspark_err(401, 'Authentication required'); RETURN; END IF;
  BEGIN
    SELECT role INTO v_role FROM qspark_users
     WHERE user_id = v_uid AND account_status = 'ACTIVE';
  EXCEPTION WHEN NO_DATA_FOUND THEN
    qspark_err(401, 'Authentication required'); RETURN;
  END;
  IF v_role <> 'SUPER_ADMIN' THEN qspark_err(403, 'Forbidden'); RETURN; END IF;

  SELECT JSON_ARRAYAGG(JSON_OBJECT(
           'created_at'  VALUE TO_CHAR(a.created_at, 'YYYY-MM-DD"T"HH24:MI:SS'),
           'action_type' VALUE a.action_type,
           'old_values'  VALUE a.old_values NULL ON NULL,
           'new_values'  VALUE a.new_values NULL ON NULL,
           'actor'       VALUE u.username NULL ON NULL) RETURNING CLOB)
    INTO v_items
    FROM (SELECT created_at, action_type, old_values, new_values, created_by
            FROM qspark_audit_logs
           WHERE action_type IN ('SYSTEM_ONLINE', 'SYSTEM_OFFLINE',
                                 'WRITE_BACKEND_CHANGE', 'SESSION_TIMEOUT_CHANGE',
                                 'PAGE_ACCESS_CHANGE')
           ORDER BY created_at DESC
           FETCH FIRST 20 ROWS ONLY) a
    LEFT JOIN qspark_users u ON u.user_id = a.created_by;

  qspark_items(v_items);
EXCEPTION WHEN OTHERS THEN
  ROLLBACK; qspark_err(500, SQLERRM);
END;!');
END;
/

COMMIT;
PROMPT Audit log GET template and handler created.

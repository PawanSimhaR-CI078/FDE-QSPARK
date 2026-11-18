-- QSPARK ORDS auth handlers (run in SQL Developer as the schema that owns qsparking.api.v3).
-- Adds:  POST api/auth/login   (token-guarded, returns password_hash for Flask to verify scrypt)
--        GET  api/auth/me      (fresh user row for _current_user)
--
-- Prerequisite (run once): store the shared secret in system_settings.
-- Value must match QSPARK_INTERNAL_TOKEN in your .env file.
INSERT INTO qspark_system_settings (setting_key, setting_value, description, created_by, created_at, updated_by, updated_at)
VALUES ('QSPARK_INTERNAL_TOKEN', '<QSPARK_INTERNAL_TOKEN from .env>',
        'Shared secret for ORDS auth login', NULL, SYSTIMESTAMP, NULL, SYSTIMESTAMP);
-- (Re-running this INSERT raises ORA-00001 — that is fine, the row already exists.)

-- 1) template for the new login route
BEGIN
  ORDS.DEFINE_TEMPLATE(
    p_module_name => 'qsparking.api.v3',
    p_pattern     => 'api/auth/login');
END;
/

-- 2) login handler. Token travels as a query param (?internal_token=...)
--    because ORDS JSON_VALUE on a long body value returned NULL.
BEGIN
  ORDS.DEFINE_HANDLER(
    p_module_name    => 'qsparking.api.v3',
    p_pattern        => 'api/auth/login',
    p_method         => 'POST',
    p_source_type    => 'plsql/block',
    p_items_per_page => 0,
    p_mimes_allowed  => 'application/json',
    p_source         => q'!
DECLARE
  v CLOB;
  v_tok VARCHAR2(200);
  v_in  VARCHAR2(200) := :internal_token;
  v_un  VARCHAR2(100) := LOWER(TRIM(JSON_VALUE(:body_text, '$.username')));
BEGIN
  BEGIN
    SELECT setting_value INTO v_tok FROM qspark_system_settings
     WHERE setting_key = 'QSPARK_INTERNAL_TOKEN';
  EXCEPTION WHEN NO_DATA_FOUND THEN v_tok := NULL; END;
  IF v_tok IS NULL OR v_in IS NULL OR v_in <> v_tok THEN
    qspark_err(403, 'Forbidden'); RETURN;
  END IF;
  IF v_un IS NULL THEN qspark_err(400, 'username required'); RETURN; END IF;
  BEGIN
    SELECT JSON_OBJECT(
             'user_id' VALUE user_id, 'admin_id' VALUE admin_id,
             'full_name' VALUE full_name, 'email' VALUE email, 'phone' VALUE phone,
             'gender' VALUE gender, 'company_name' VALUE company_name,
             'username' VALUE username, 'role' VALUE role,
             'wallet_balance' VALUE wallet_balance, 'account_status' VALUE account_status,
             'password_hash' VALUE password_hash, 'created_at' VALUE created_at)
      INTO v FROM qspark_users
     WHERE (LOWER(username) = v_un OR LOWER(email) = v_un)
       AND account_status = 'ACTIVE';
  EXCEPTION WHEN NO_DATA_FOUND THEN qspark_err(401, 'Invalid username/email or password'); RETURN;
  END;
  qspark_json(v);
END;!');
END;
/

-- 3) GET api/auth/me handler on the existing template
BEGIN
  ORDS.DEFINE_HANDLER(
    p_module_name    => 'qsparking.api.v3',
    p_pattern        => 'api/auth/me',
    p_method         => 'GET',
    p_source_type    => 'plsql/block',
    p_items_per_page => 0,
    p_mimes_allowed  => 'application/json',
    p_source         => q'!
DECLARE v CLOB;
  v_uid NUMBER := qspark_num(:actor_user_id);
BEGIN
  IF v_uid IS NULL THEN qspark_err(401, 'Authentication required'); RETURN; END IF;
  BEGIN
    SELECT JSON_OBJECT(
             'user_id' VALUE user_id, 'admin_id' VALUE admin_id,
             'full_name' VALUE full_name, 'email' VALUE email, 'phone' VALUE phone,
             'gender' VALUE gender, 'company_name' VALUE company_name,
             'username' VALUE username, 'role' VALUE role,
             'wallet_balance' VALUE wallet_balance, 'account_status' VALUE account_status,
             'created_at' VALUE created_at)
      INTO v FROM qspark_users WHERE user_id = v_uid;
  EXCEPTION WHEN NO_DATA_FOUND THEN qspark_err(404, 'User not found'); RETURN; END;
  qspark_json(v);
END;!');
END;
/

COMMIT;

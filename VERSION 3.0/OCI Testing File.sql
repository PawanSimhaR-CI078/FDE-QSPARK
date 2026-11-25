--QSPARK_ADMIN_USERS_V1
SELECT user_id, username, role, account_status
FROM QSPARK_USERS
WHERE role IN ('ADMIN','SUPER_ADMIN') AND account_status = 'ACTIVE';

--POST - CREATE NEW USER
SELECT user_id, username, account_status, updated_by, updated_at
FROM QSPARK_USERS WHERE user_id =55;

--PUT - UPDATE EXISTING USER
SELECT user_id, full_name, username, role, account_status, wallet_balance
FROM QSPARK_USERS WHERE user_id = 54;

--POST - UPDATE WALLET
SELECT full_name, wallet_balance
FROM QSPARK_USERS WHERE user_id = 54;

--DELETE - DELETED THE USER
SELECT * FROM QSPARK_USERS WHERE user_id=54;

SELECT user_id, username, account_status, updated_by, updated_at
FROM QSPARK_USERS WHERE user_id = 55;

SELECT full_name, email, phone, gender, company_name
FROM qspark_users WHERE user_id = 1;

UPDATE qspark_system_settings
   SET setting_value = '<KkAY934mWJh_zp_-ljvjQY7RVOoQ4CrK0UeNWG2rpEs>', updated_at = SYSTIMESTAMP
 WHERE setting_key = 'QSPARK_INTERNAL_TOKEN';
COMMIT;

select * from common_error_log;

desc common_error_log;
select * from common_error_log;

select * from common_error_log;
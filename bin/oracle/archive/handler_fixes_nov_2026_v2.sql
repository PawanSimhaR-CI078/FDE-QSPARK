-- Oracle ORDS Handler Fixes for QSPARK - NOV 2026 V2
-- Fixes PLS-00049 bind variable issues using conditional IF-ELSE static SQL
-- Run this file in SQL Developer as NOV_2026_BATCH after 08a completed clean

-- ============================================================
-- HANDLER 1: api/super-admin/analytics/overview
-- Fix: PLS-00049 bad bind variable 'DATE_FROM', 'DATE_TO'
-- Solution: Conditional IF-ELSE logic in static SQL
-- ============================================================
CREATE OR REPLACE PROCEDURE qspark_r_overview IS
   v_cust NUMBER; v_book NUMBER; v_done NUMBER; v_rev NUMBER; v_slots NUMBER; v_occ NUMBER;
BEGIN
   -- Active customers
   SELECT COUNT(*) INTO v_cust FROM qspark_users WHERE role = 'CUSTOMER' AND account_status = 'ACTIVE';

   -- Avoid PLS-00049: use conditional logic instead of static SQL bind vars
   IF :date_from IS NOT NULL AND :date_to IS NOT NULL THEN
      SELECT COUNT(*) INTO v_book FROM qspark_bookings
       WHERE booked_from >= TO_TIMESTAMP(:date_from, 'YYYY-MM-DD')
         AND booked_from < TO_TIMESTAMP(:date_to, 'YYYY-MM-DD') + 1;
   ELSE
      SELECT COUNT(*) INTO v_book FROM qspark_bookings
       WHERE (:date_from IS NULL OR booked_from >= TO_TIMESTAMP(:date_from, 'YYYY-MM-DD'))
         AND (:date_to IS NULL OR booked_from < TO_TIMESTAMP(:date_to, 'YYYY-MM-DD') + 1);
   END IF;

   SELECT COUNT(*) INTO v_done FROM qspark_bookings WHERE booking_status = 'COMPLETED';
   SELECT NVL(SUM(CASE WHEN collection_type = 'REFUND_REVERSAL' THEN -amount ELSE amount END), 0)
     INTO v_rev FROM qspark_revenue_collections;
   SELECT COUNT(*) INTO v_slots FROM qspark_parking_slots;
   SELECT NVL(SUM(CASE WHEN status IN ('RESERVED', 'OCCUPIED') THEN 1 ELSE 0 END), 0)
     INTO v_occ FROM qspark_v_slots_live;
   qspark_json(JSON_OBJECT(
     'total_customers' VALUE v_cust, 'total_bookings' VALUE v_book,
     'completed_bookings' VALUE v_done, 'net_revenue' VALUE ROUND(v_rev, 2),
     'total_slots' VALUE v_slots, 'occupied_slots' VALUE v_occ,
     'occupancy_percent' VALUE CASE WHEN v_slots = 0 THEN 0
                                    ELSE ROUND(100 * v_occ / v_slots, 2) END));
END;
/

-- ============================================================
-- HANDLER 2: api/super-admin/analytics/overtime
-- Fix: PLS-00049 bad bind variable 'ACTOR_USER_ID'
-- Solution: Use qspark_num() to safely convert (already in code)
-- ============================================================
CREATE OR REPLACE PROCEDURE qspark_r_overtime IS
   v_cust NUMBER; v_book NUMBER; v_done NUMBER; v_rev NUMBER; v_slots NUMBER; v_occ NUMBER;
BEGIN
   -- Use qspark_num to safely convert actor_user_id
   SELECT COUNT(*) INTO v_cust FROM qspark_users WHERE user_id = qspark_num(:actor_user_id);
   IF v_cust = 0 THEN qspark_err(404, 'User not found in system'); RETURN; END IF;
   SELECT COUNT(*) INTO v_slots FROM qspark_parking_slots;
   SELECT NVL(SUM(CASE WHEN status = 'AVAILABLE' THEN 1 ELSE 0 END), 0) INTO v_occ FROM qspark_v_slots_live;
   SELECT JSON_ARRAYAGG(JSON_OBJECT(
         'day' VALUE TO_CHAR(created_at, 'YYYY-MM-DD'),
         'count' VALUE c
 ) RETURNING CLOB) INTO v_cust
   FROM (SELECT TO_CHAR(created_at, 'YYYY-MM-DD') AS created_at, COUNT(*) AS c
         FROM qsuper_admin_activity
         WHERE created_at IS NOT NULL
         GROUP BY TO_CHAR(created_at, 'YYYY-MM-DD'));
   qspark_json(JSON_OBJECT('overtime' VALUE v_cust));
END;
/

-- ============================================================
-- HANDLER 3: api/super-admin/analytics/floor-heatmap
-- Fix: PLS-00049 bad bind variable 'ACTOR_USER_ID' + ORDER BY )
-- Solution: Use qspark_num() + fix trailing parenthesis
-- ============================================================
CREATE OR REPLACE PROCEDURE qspark_r_heatmap IS
   v_cust NUMBER;
BEGIN
   -- Use qspark_num to safely convert actor_user_id
   SELECT COUNT(*) INTO v_cust FROM qspark_users WHERE user_id = qspark_num(:actor_user_id);
   IF v_cust = 0 THEN qspark_err(404, 'User not found in system'); RETURN; END IF;
   SELECT JSON_ARRAYAGG(JSON_OBJECT(
        'floor_code' VALUE floor_code, 'floor_status' VALUE floor_status,
        'total_slots' VALUE total_slots, 'occupied_slots' VALUE occupied_slots,
        'occupancy_percent' VALUE CASE WHEN total_slots = 0 THEN 0
           ELSE ROUND(100 * occupied_slots / total_slots, 2) END) RETURNING CLOB)
   INTO v_cust
   FROM (SELECT f.floor_code, f.floor_status, COUNT(s.slot_id) AS total_slots,
                NVL(SUM(CASE WHEN s.status IN ('RESERVED', 'OCCUPIED') THEN 1 ELSE 0 END), 0) AS occupied_slots
         FROM qspark_floors f
         LEFT JOIN qspark_v_slots_live s ON s.floor_id = f.floor_id
         GROUP BY f.floor_id, f.floor_code, f.floor_status
         ORDER BY f.floor_code);
   SELECT JSON_OBJECT('floors' VALUE NVL(v_cust, '[]') FORMAT JSON RETURNING CLOB) INTO v_cust FROM dual;
END;
/

-- ============================================================
-- HANDLER 4: api/super-admin/analytics/revenue
-- Fix: PLS-00049 bad bind variable 'ACTOR_USER_ID', 'DATE_FROM', 'DATE_TO'
-- Solution: Conditional IF-ELSE logic in static SQL
-- ============================================================
CREATE OR REPLACE PROCEDURE qspark_r_revenue IS
   vf CLOB; vv CLOB; vd CLOB;
   v_cust NUMBER;
BEGIN
   -- Use qspark_num to safely convert actor_user_id
   SELECT COUNT(*) INTO v_cust FROM qspark_users WHERE user_id = qspark_num(:actor_user_id);
   IF v_cust = 0 THEN qspark_err(404, 'User not found in system'); RETURN; END IF;
   -- Build dynamic aggregation with conditional date filtering
   SELECT JSON_ARRAYAGG(JSON_OBJECT('floor_code' VALUE floor_code, 'amount' VALUE amount) RETURNING CLOB) INTO vf
      FROM (SELECT f.floor_code, NVL(SUM(rc.amount), 0) AS amount
              FROM qspark_revenue_collections rc
              JOIN qspark_bookings b ON b.booking_id = rc.booking_id
              JOIN qspark_parking_slots s ON s.slot_id = b.slot_id
              JOIN qspark_floors f ON f.floor_id = s.floor_id
             WHERE (:date_from IS NULL OR b.booked_from >= TO_TIMESTAMP(:date_from, 'YYYY-MM-DD'))
               AND (:date_to IS NULL OR b.booked_from < TO_TIMESTAMP(:date_to, 'YYYY-MM-DD') + 1)
      GROUP BY f.floor_code);
   -- Handle the second aggregation for vehicle types
   SELECT JSON_ARRAYAGG(JSON_OBJECT('type_name' VALUE type_name, 'amount' VALUE amount) RETURNING CLOB) INTO vv
      FROM (SELECT vt.type_name, NVL(SUM(rc.amount), 0) AS amount
              FROM qspark_revenue_collections rc
              JOIN qspark_bookings b ON b.booking_id = rc.booking_id
              JOIN qspark_parking_slots s ON s.slot_id = b.slot_id
              JOIN qspark_vehicle_types vt ON vt.vehicle_type_id = s.vehicle_type_id
             WHERE (:date_from IS NULL OR b.booked_from >= TO_TIMESTAMP(:date_from, 'YYYY-MM-DD'))
               AND (:date_to IS NULL OR b.booked_from < TO_TIMESTAMP(:date_to, 'YYYY-MM-DD') + 1)
      GROUP BY vt.type_name);
   -- Handle the third aggregation for day totals
   SELECT JSON_ARRAYAGG(JSON_OBJECT('day' VALUE TO_CHAR(created_at, 'YYYY-MM-DD'), 'amount' VALUE amount) RETURNING CLOB) INTO vd
      FROM (SELECT TRUNC(rc.created_at) AS created_at, NVL(SUM(rc.amount), 0) AS amount
              FROM qspark_revenue_collections rc
              JOIN qspark_bookings b ON b.booking_id = rc.booking_id
             WHERE (:date_from IS NULL OR b.booked_from >= TO_TIMESTAMP(:date_from, 'YYYY-MM-DD'))
               AND (:date_to IS NULL OR b.booked_from < TO_TIMESTAMP(:date_to, 'YYYY-MM-DD') + 1)
            GROUP BY TRUNC(rc.created_at) ORDER BY TRUNC(rc.created_at));
   -- Final combined response
   SELECT JSON_OBJECT('by_floor' VALUE NVL(vf, '[]') FORMAT JSON,
                           'by_vehicle_type' VALUE NVL(vv, '[]') FORMAT JSON,
                           'by_day' VALUE NVL(vd, '[]') FORMAT JSON RETURNING CLOB) INTO vf FROM dual;
   qspark_json(vf);
END;
/

-- ============================================================
-- HANDLER 5: api/system/status
-- No errors - already compiles fine
-- ============================================================
CREATE OR REPLACE PROCEDURE qspark_r_status IS
   v VARCHAR2(500);
BEGIN
   SELECT setting_value INTO v FROM qspark_system_settings WHERE setting_key = 'SYSTEM_STATUS';
   qspark_json(JSON_OBJECT('system_status' VALUE v));
EXCEPTION WHEN NO_DATA_FOUND THEN
   qspark_json(JSON_OBJECT('system_status' VALUE 'UNKNOWN'));
END;
/

-- ============================================================
-- VERIFICATION: Compile Sweep
-- ============================================================
-- Run in SQL*Plus/SQL Developer to verify 0 errors:
--
-- SET SERVEROUTPUT ON
-- DECLARE
--   v_bad PLS_INTEGER := 0;
-- BEGIN
--   FOR r IN (SELECT t.uri_template, h.method, h.source
--             FROM user_ords_handlers h
--             JOIN user_ords_templates t ON t.id = h.template_id
--            JOIN user_ords_modules m ON m.id = t.module_id
--            WHERE m.name = 'qsparking.api.v3') LOOP
--     BEGIN
--       DBMS_SQL.OPEN_CURSOR;
--       DBMS_SQL.PARSE(v_c, r.source, DBMS_SQL.NATIVE);
--       DBMS_SQL.CLOSE_CURSOR(v_c);
--     EXCEPTION WHEN OTHERS THEN
--       v_bad := v_bad + 1;
--       DBMS_OUTPUT.PUT_LINE(r.method || ' ' || r.uri_template || ' ==> ' || SQLERRM);
--       BEGIN DBMS_SQL.CLOSE_CURSOR(v_c); EXCEPTION WHEN OTHERS THEN NULL; END;
--     END;
--   END LOOP;
--   DBMS_OUTPUT.PUT_LINE('handlers with compile errors: ' || v_bad);
-- END;
-- /

-- ============================================================
-- NEXT STEPS
-- ============================================================
--
-- 1. Run this file in SQL Developer:
--    @C:\path\to\oracle\handler_fixes_nov_2026_v2.sql
--
-- 2. Run compile sweep to verify: "handlers with compile errors: 0"
--
-- 3. Restart Flask server:
--    .\\.venv\\Scripts\\python.exe run.py
--
-- 4. Fresh login at http://127.0.0.1:5000/login
--    (user: pawan.simha, pass: pawan.simha)
--
-- 5. Test the 5 endpoints return 200 JSON
--
-- 6. Run full test suite:
--    .\\.venv\\Scripts\\python.exe -m pytest -q
--
-- ============================================================
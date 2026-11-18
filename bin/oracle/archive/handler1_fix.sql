-- Handler 1 fix: api/super-admin/analytics/overview
-- Fix PLS-00049: bad bind variable 'DATE_FROM' and 'DATE_TO'
-- Replace the static SQL with conditional IF-ELSE logic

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
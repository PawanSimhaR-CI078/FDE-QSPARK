import re
import sys

with open('oracle/08b_ords_reads.sql', 'r', encoding='utf-8') as f:
    content = f.read()

# Handler 1: Remove old DECLARE block from overview handler
# Read the file and use a regex that matches the block more flexibly
pattern1 = r'DECLARE v_cust NUMBER; v_book NUMBER; v_done NUMBER; v_rev NUMBER;\n        v_slots NUMBER; v_occ NUMBER;\nBEGIN\n  SELECT COUNT\\(\\*\\) INTO v_cust FROM qspark_users WHERE role = .CUSTOMER. AND account_status = .ACTIVE.;\n  SELECT COUNT\\(\\*\\) INTO v_book FROM qspark_bookings\n   WHERE \\(:date_from IS NULL OR booked_from >= TO_TIMESTAMP(:date_from, .YYYY-MM-DD.)\\)\n      AND \\(:date_to IS NULL OR booked_from < TO_TIMESTAMP(:date_to, .YYYY-MM-DD. + 1\\);\\n  SELECT COUNT\\(\\*\\) INTO v_done FROM qspark_bookings WHERE booking_status = .COMPLETED.;\\n  SELECT NVL\\(SUM\\(CASE WHEN collection_type = .REFUND_REVERSAL. THEN -amount ELSE amount END\\), 0\\)\\n    INTO v_rev FROM qspark_revenue_collections;\\n  SELECT COUNT\\(\\*\\) INTO v_slots FROM qspark_parking_slots;\\n  SELECT NVL\\(SUM\\(CASE WHEN status IN .RESERVED, .OCCUPIED. THEN 1 ELSE 0 END\\), 0\\)\\n    Into v_occ FROM qspark_v_slots_live;\\n  qspark_json\\(JSON_OBJECT\\(\\n    .total_customers. VALUE v_cust, .total_bookings. VALUE v_book,\\n    .completed_bookings. VALUE v_done, .net_revenue. VALUE ROUND\\(v_rev, 2\\),\\n    .total_slots. VALUE v_slots, .occupied_slots. VALUE v_occ,\\n    .occupancy_percent. VALUE CASE WHEN v_slots = 0 THEN 0\\n                                       ELSE ROUND\\(100 * v_occ / v_slots, 2\\) END\\)\\);\\nEND;!\);'

# Try simpler approach: just use string replace with a unique marker
# Let me just try removing from 'DECLARE v_cust NUMBER' to the next 'qspark_h' line

# Find position of DECLARE v_cust NUMBER
pos1 = content.find('DECLARE v_cust NUMBER; v_book NUMBER')
if pos1 >= 0:
    # Find the next qspark_h after this position
    next_qspark = content.find("qspark_h", pos1 + 1)
    if next_qspark >= 0:
        # Find the END;!); that belongs to this block
        # It should be followed by a blank line and then the next qspark_h
        end_pos = content.find('END;!);', next_qspark)
        if end_pos >= 0:
            # Check if there's a blank line after END;!);
            after_end = content[end_pos + 7:end_pos + 20]
            if '\n\n' in after_end or content[end_pos + 7] == '\n':
                # Remove from DECLARE v_cust through END;!);\n\n
                content = content[:pos1] + content[end_pos + 7:]
                print('Handler 1 old block removed by position')
            else:
                # Just remove from DECLARE v_cust through END;!);
                content = content[:pos1] + content[end_pos + 7:end_pos + 8]
                print('Handler 1 partially removed')
        else:
            print('Handler 1: END;!); not found after qspark_h')
    else:
        print('Handler 1: no next qspark_h found')
else:
    print('Handler 1: DECLARE v_cust NUMBER not found')

# handler 2: overtime
pos2 = content.find("DECLARE v CLOB;")
if pos2 >= 0:
    # Find next qspark_h
    next_qspark2 = content.find("qspark_h", pos2 + 1)
    if next_qspark2 >= 0:
        end_pos2 = content.find('END;!);', next_qspark2)
        if end_pos2 >= 0:
            content = content[:pos2] + content[end_pos2 + 7:]
            print('Handler 2 old block removed by position')
        else:
            print('Handler 2: END;!); not found')
    else:
        print('Handler 2: no next qspark_h found')
else:
    print('Handler 2: DECLARE v CLOB; not found')

# handler 3: heatmap
pos3 = content.find("DECLARE v CLOB;", 1000)  # search after handler 2
if pos3 >= 0:
    next_qspark3 = content.find("qspark_h", pos3 + 1)
    if next_qspark3 >= 0:
        end_pos3 = content.find('END;!);', next_qspark3)
        if end_pos3 >= 0:
            content = content[:pos3] + content[end_pos3 + 7:]
            print('Handler 3 old block removed by position')
        else:
            print('Handler 3: END;!); not found')
    else:
        print('Handler 3: no next qspark_h found')
else:
    print('Handler 3: DECLARE v CLOB; not found')

# handler 4: revenue
pos4 = content.find("DECLARE vf CLOB; vv CLOB; vd CLOB;")
if pos4 >= 0:
    next_qspark4 = content.find("qspark_h", pos4 + 1)
    if next_qspark4 >= 0:
        end_pos4 = content.find('END;!);', next_qspark4)
        if end_pos4 >= 0:
            content = content[:pos4] + content[end_pos4 + 7:]
            print('Handler 4 old block removed by position')
        else:
            print('Handler 4: END;!); not found')
    else:
        print('Handler 4: no next qspark_h found')
else:
    print('Handler 4: DECLARE vf CLOB; vv CLOB; vd CLOB; not found')

# handler 5: status
pos5 = content.find("DECLARE v VARCHAR2(500);")
if pos5 >= 0:
    next_qspark5 = content.find("qspark_h", pos5 + 1)
    if next_qspark5 >= 0:
        end_pos5 = content.find('END;!);', next_qspark5)
        if end_pos5 >= 0:
            content = content[:pos5] + content[end_pos5 + 7:]
            print('Handler 5 old block removed by position')
        else:
            print('Handler 5: END;!); not found')
    else:
        print('Handler 5: no next qspark_h found')
else:
    print('Handler 5: DECLARE v VARCHAR2(500); not found')

with open('oracle/08b_ords_reads.sql', 'w', encoding='utf-8') as f:
    f.write(content)

print('\\nFile updated')
import re

with open('oracle/08b_ords_reads.sql', 'r', encoding='utf-8') as f:
    content = f.read()

# handler 1: overview - replace DECLARE v_cust line with BEGIN qspark_r_overview line
# This is a simple string replacement
old1 = "DECLARE v_cust NUMBER; v_book NUMBER; v_done NUMBER; v_rev NUMBER;"
new1 = "BEGIN qspark_r_overview(:date_from, :date_to); END;!);"

if old1 in content:
    content = content.replace(old1, new1)
    print('Handler 1: replaced DECLARE line')
else:
    print('Handler 1: DECLARE v_cust line NOT found')

# handler 2: overtime - replace DECLARE v CLOB; line
old2 = "DECLARE v CLOB;"
new2 = "BEGIN qspark_r_overtime(:actor_user_id); END;!);"

if old2 in content:
    content = content.replace(old2, new2)
    print('Handler 2: replaced DECLARE line')
else:
    print('Handler 2: DECLARE v CLOB line NOT found')

# handler 3: heatmap - replace DECLARE v CLOB; line (search after handler 2)
old3 = "DECLARE v CLOB;"
idx3 = content.find(old3)
if idx3 < 0:
    old3 = "DECLARE v CLOB;"
    idx3 = content.find(old3, 2000)  # search after handler 2 area
if idx3 >= 0:
    print('Handler 3: found DECLARE v CLOB at index', idx3)
else:
    print('Handler 3: DECLARE v CLOB line NOT found')

# handler 4: revenue - replace DECLARE vf CLOB; vv CLOB; vd CLOB; line
old4 = "DECLARE vf CLOB; vv CLOB; vd CLOB;"
new4 = "BEGIN qspark_r_revenue(:actor_user_id, :date_from, :date_to); END;!);"

if old4 in content:
    content = content.replace(old4, new4)
    print('Handler 4: replaced DECLARE line')
else:
    print('Handler 4: DECLARE vf CLOB line NOT found')

# handler 5: status - replace DECLARE v VARCHAR2(500); line
old5 = "DECLARE v VARCHAR2(500);"
new5 = "BEGIN qspark_r_status; END;!);"

if old5 in content:
    content = content.replace(old5, new5)
    print('Handler 5: replaced DECLARE line')
else:
    print('Handler 5: DECLARE v VARCHAR2(500;) line NOT found')

with open('oracle/08b_ords_reads.sql', 'w', encoding='utf-8') as f:
    f.write(content)

print('\\nFile updated')
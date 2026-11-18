with open('oracle/08b_ords_reads.sql', 'r', encoding='utf-8') as f:
    content = f.read()

# Handler 1: overview - remove old DECLARE block that's below the new BEGIN block
# The current structure has: qspark_h line + BEGIN qspark_r_overview + old DECLARE block + old END;!');
# We need to remove the old DECLARE block (lines 573-591 in the original file, but positions may vary)

# Pattern: match from DECLARE v_cust through old END;!'); but only the one after the new BEGIN block
# For handler 1, the old DECLARE block starts with "DECLARE v_cust NUMBER; v_book NUMBER;..."

# Let me search for each handler's old DECLARE block and remove it

# Handler 1: overview - old DECLARE starts with "DECLARE v_cust NUMBER; v_book NUMBER;"
h1_old = "DECLARE v_cust NUMBER; v_book NUMBER; v_done NUMBER; v_rev NUMBER;"
h1_new = ""

idx = content.find(h1_old)
if idx >= 0:
    # Find the old END;!); that belongs to this handler
    # It should be after the old code block
    # Remove from DECLARE v_cust through and including the old END;!);
    # But I need to find the exact end position
    
    # Print context
    print('Handler 1: found DECLARE v_cust at index', idx)
    print('Context:')
    print(content[idx:idx+500])
    
    # Find the END;!); that comes after the old code
    # The old code ends with qspark_json and END;!);
    end_marker = "  qspark_json(JSON_OBJECT(")
    end_idx = content.find(end_marker, idx)
    if end_idx >= 0:
        # Find the END;!); after this
        after_end_marker = content[end_idx:]
        end_terminator = after_end_marker.find("END;!);")
        if end_terminator >= 0:
            actual_end = end_idx + end_terminator + len("END;!);")
            print('Removing handler 1 old block from', idx, 'to', actual_end)
            content = content[:idx] + content[actual_end:]
            print('Handler 1 old block removed')
        else:
            print('END;!); not found after qspark_json')
    else:
        print('qspark_json not found after DECLARE v_cust')
else:
    print('Handler 1: DECLARE v_cust NUMBER not found')

# Handler 2: overtime - old DECLARE starts with "DECLARE v CLOB;"
h2_old = "DECLARE v CLOB;"
idx2 = content.find(h2_old)
if idx2 >= 0:
    print('Handler 2: found DECLARE v CLOB at index', idx2)
    # Print context
    print('Context:')
    print(content[idx2:idx2+300])
    
    # Find the old END;!); after the old code
    exc_marker = "EXCEPTION WHEN NO_DATA_FOUND"
    exc_idx = content.find(exc_marker, idx2)
    if exc_idx >= 0:
        # Find END;!); after the exception handler
        after_exc = content[exc_idx:]
        end_terminator = after_exc.find("END;!);")
        if end_terminator >= 0:
            actual_end = exc_idx + end_terminator + len("END;!);")
            print('Removing handler 2 old block from', idx2, 'to', actual_end)
            content = content[:idx2] + content[actual_end:]
            print('Handler 2 old block removed')
        else:
            print('END;!); not found after exception')
    else:
        print('Exception handler marker not found')
else:
    print('Handler 2: DECLARE v CLOB not found')

# Handler 3: heatmap - old DECLARE starts with "DECLARE v CLOB;"
h3_old = "DECLARE v CLOB;"
idx3 = content.find(h3_old, 1000)  # search after handler 2
if idx3 >= 0:
    print('Handler 3: found DECLARE v CLOB at index', idx3)
    print('Context:')
    print(content[idx3:idx3+300])
    
    exc_marker = "EXCEPTION WHEN NO_DATA_FOUND"
    exc_idx = content.find(exc_marker, idx3)
    if exc_idx >= 0:
        after_exc = content[exc_idx:]
        end_terminator = after_exc.find("END;!);")
        if end_terminator >= 0:
            actual_end = exc_idx + end_terminator + len("END;!);")
            print('Removing handler 3 old block from', idx3, 'to', actual_end)
            content = content[:idx3] + content[actual_end:]
            print('Handler 3 old block removed')
        else:
            print('END;!); not found after exception')
    else:
        print('Exception handler marker not found')
else:
    print('Handler 3: DECLARE v CLOB not found')

# Handler 4: revenue - old DECLARE starts with "DECLARE vf CLOB; vv CLOB; vd CLOB;"
h4_old = "DECLARE vf CLOB; vv CLOB; vd CLOB;"
idx4 = content.find(h4_old)
if idx4 >= 0:
    print('Handler 4: found DECLARE vf CLOB at index', idx4)
    print('Context:')
    print(content[idx4:idx4+500])
    
    exc_marker = "EXCEPTION WHEN NO_DATA_FOUND"
    exc_idx = content.find(exc_marker, idx4)
    if exc_idx >= 0:
        after_exc = content[exc_idx:]
        end_terminator = after_exc.find("END;!);")
        if end_terminator >= 0:
            actual_end = exc_idx + end_terminator + len("END;!);")
            print('Removing handler 4 old block from', idx4, 'to', actual_end)
            content = content[:idx4] + content[actual_end:]
            print('Handler 4 old block removed')
        else:
            print('END;!); not found after exception')
    else:
        print('Exception handler marker not found')
else:
    print('Handler 4: DECLARE vf CLOB not found')

# Handler 5: status - old DECLARE starts with "DECLARE v VARCHAR2(500);"
h5_old = "DECLARE v VARCHAR2(500);"
idx5 = content.find(h5_old)
if idx5 >= 0:
    print('Handler 5: found DECLARE v VARCHAR2(500;) at index', idx5)
    print('Context:')
    print(content[idx5:idx5+300])
    
    exc_marker = "EXCEPTION WHEN NO_DATA_FOUND"
    exc_idx = content.find(exc_marker, idx5)
    if exc_idx >= 0:
        after_exc = content[exc_idx:]
        end_terminator = after_exc.find("END;!);")
        if end_terminator >= 0:
            actual_end = exc_idx + end_terminator + len("END;!);")
            print('Removing handler 5 old block from', idx5, 'to', actual_end)
            content = content[:idx5] + content[actual_end:]
            print('Handler 5 old block removed')
        else:
            print('END;!); not found after exception')
    else:
        print('Exception handler marker not found')
else:
    print('Handler 5: DECLARE v VARCHAR2(500;) not found')

with open('oracle/08b_ords_reads.sql', 'w', encoding='utf-8') as f:
    f.write(content)

print('\\nFile updated successfully')
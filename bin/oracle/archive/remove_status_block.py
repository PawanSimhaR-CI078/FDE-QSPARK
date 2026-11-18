with open('oracle/08b_ords_reads.sql', 'r', encoding='utf-8') as f:
    content = f.read()

# The old status handler DECLARE block to remove
# It starts with "DECLARE v VARCHAR2(500);" and ends with the old "END;!);"
# This block comes after the "system reads" comment

old_block_start = "DECLARE v VARCHAR2(500);"
old_block_end = "EXCEPTION WHEN NO_DATA_FOUND THEN\n  qspark_json(JSON_OBJECT('system_status' VALUE 'ONLINE'));\nEND;!);"

# Find and remove
idx = content.find(old_block_start)
if idx >= 0:
    # Find the end marker
    end_marker = "EXCEPTION WHEN NO_DATA_FOUND THEN\n  qspark_json(JSON_OBJECT('system_status' VALUE 'ONLINE'));\\nEND;!);"
    # Actually, let me just find the pattern differently
    
    # Print context around the start
    print('Found DECLARE at index', idx)
    print('Context:')
    print(content[idx:idx+300])
    
    # Try removing from DECLARE through the end of the old block
    # The old block is: DECLARE v VARCHAR2(500);...\nEND;!);
    # Let me find the END;!); that comes after the exception handler
    
    # Search for the pattern: EXCEPTION WHEN NO_DATA_FOUND THEN
    exc_idx = content.find("EXCEPTION WHEN NO_DATA_FOUND THEN")
    if exc_idx >= 0:
        # Find the END;!); after the exception handler
        after_exc = content[exc_idx:]
        end_idx = after_exc.find("END;!);")
        if end_idx >= 0:
            # The actual end position in the full content
            actual_end = exc_idx + end_idx + len("END;!);")
            print('Removing from DECLARE v VARCHAR2(500;) through END;!);')
            print('Start:', idx)
            print('End:', actual_end)
            content = content[:idx] + content[actual_end:]
            print('Block removed successfully')
        else:
            print('END;!); not found after exception handler')
    else:
        print('Exception handler marker not found')
else:
    print('DECLARE v VARCHAR2(500;) not found')

with open('oracle/08b_ords_reads.sql', 'w', encoding='utf-8') as f:
    f.write(content)

print('\\nFile updated')
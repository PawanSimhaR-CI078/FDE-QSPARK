with open('oracle/08b_ords_reads.sql', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print('Total lines:', len(lines))

# Remove old code blocks for each handler
# Handler 2: remove old code lines 576-589 (indices 575-588)
# These lines are: BEGIN through END;'); for the overtime handler
# After handler 1 removal, handler 2 old code is at indices 575-588

# handler 2: remove indices 575-588 (14 lines: lines 576-589)
# New file = lines[:575] + lines[589:]
# lines[:575] = indices 0-574 = lines 1-575
# lines[589:] = indices 589+ = lines 590+

# But wait, after handler 1 removal, the indices have shifted.
# Let me just remove by matching content instead of indices.

# Actually, let me use a different approach: I'll identify the old code blocks by their content
# and remove them using string replacement.

# Handler 2 old code starts with "BEGIN" and ends with "END;');" for the overtime handler
# Let me find and remove it

# Find the overtime handler's old code block
# It should be after the BEGIN qspark_r_overtime line and before the next qspark_h

# Let me search for "BEGIN" followed by the old SELECT JSON_ARRAYAGG for overtime
# and remove until the END;'); 

# Actually, let me just use the edit tool approach like I did for the DECLARE lines.
# The edit tool worked when I matched from the qspark_h line through the DECLARE line.

# For handler 2, I'll match from the qspark_h line through the old code to the END;');,
# and replace with just the BEGIN block (which is already there) plus a blank line.

# But the edit tool had issues with multi-line matches. Let me try a different approach.

# Let me just remove lines 576-589 (indices 575-588) using Python line manipulation.
# First, let me check the current state more carefully.

# handler 2 old code removal: indices 575-588
# But need to adjust for the handler 1 removal that already happened.

# Actually, let me just remove from the current file using line numbers.
# After handler 1 fix, handler 2 old code is at lines 576-589 (1-based).
# In 0-based indices: 575-588.

# Remove indices 575-588 (14 lines) and rebuild
new_lines = lines[:575] + lines[589:]

with open('oracle/08b_ords_reads.sql', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print('Handler 2 old code removed')
print('New file has', len(new_lines), 'lines')
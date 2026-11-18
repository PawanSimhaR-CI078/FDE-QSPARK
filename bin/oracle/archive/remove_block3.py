with open('oracle/08b_ords_reads.sql', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print('Total lines:', len(lines))

# Handler 3: remove old code after BEGIN qspark_r_heatmap on line 578
# Current structure:
# Line 577: qspark_h heatmap
# Line 578: BEGIN qspark_r_heatmap(:actor_user_id); END!');  <- new BEGIN block (kept)
# Lines 579-594: old code to remove (16 lines: BEGIN through END!');)
# Line 595: blank
# Line 596: qspark_h revenue

# Handler 3 old code: lines 579-594 (indices 578-593)
# Remove indices 578-593, keep lines[:578] + lines[594:]
# But wait, after handler 2 removal, indices have shifted.

# Let me just remove by content matching instead.
# The old code for handler 3 starts with "BEGIN" on line 579 and ends with "END;');" on line 594.

# Actually, let me just remove indices 578-593 (16 lines: lines 579-594)
# New file = lines[:578] + lines[594:]
# lines[:578] = lines 1-578 (qspark_h heatmap + BEGIN block)
# lines[594:] = lines 595+ (blank + next handler)

# handler 3 removal
new_lines = lines[:578] + lines[594:]

with open('oracle/08b_ords_reads.sql', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print('Handler 3 old code removed')
print('New file has', len(new_lines), 'lines')
with open('oracle/08b_ords_reads.sql', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print('Total lines:', len(lines))

# Handler 1: already removed (lines 573-591 removed, now blank line at 573)
# Handler 2: remove old code after BEGIN block on line 575
# Current structure after handler 1 fix:
# Line 571: qspark_h overview
# Line 572: BEGIN qspark_r_overview
# Line 573: blank (removed old code)
# Line 574: qspark_h overtime
# Line 575: BEGIN qspark_r_overtime
# Lines 576-589: old code to remove (14 lines: BEGIN through END;!');)
# Line 590: blank
# Line 591: qspark_h heatmap

# Handler 2 old code: lines 576-589 (indices 575-588)
# Remove indices 575-588, keep lines[589:]
# But need to be careful about the line indices after previous removal

# Actually, let me just remove from line 576 (index 575) through line 589 (index 588)
# and rebuild the file.

# handler 2: remove indices 575-588 (14 lines)
# After handler 1 removal, the line indices have shifted. 
# Original handler 2 old code was at lines 595-608, but after handler 1 removal,
# it shifted up by 19 lines (from 698-679=19). 

# Let me take a completely different approach: just use the edit tool for each handler,
# since it worked for the DECLARE → BEGIN replacements.

print("Taking edit tool approach for remaining handlers")

# Actually, let me just continue with the edit tool, matching from known text
print("Handler 2: will use edit tool")
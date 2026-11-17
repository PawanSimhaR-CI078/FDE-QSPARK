with open('oracle/08b_ords_reads.sql', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Remove old code blocks after each handler's BEGIN block
# Handler 1: remove indices 572-590 (old code + old END;');), keep index 591 (blank line)
# Handler 2: remove indices 594-607 (old code + old END;');), keep index 608
# Handler 3: remove indices 612-626 (old code + old END;');), keep index 627
# Handler 4: remove indices 632-661 (old code + old END;');), keep index 662
# Handler 5: remove indices 671-674 (old code + old END;');), keep index 675

# But first, let me check the current line count and adjust
print('Total lines:', len(lines))

# handler 1: indices 572-590 = 19 lines to remove
# After removal, new file = lines[:572] + lines[591:]
# lines[:572] = lines 1-572 (qspark_h + BEGIN block)
# lines[591:] = lines 592+ (blank + next handler)

# handler 1 removal
new_lines = lines[:572] + lines[591:]

with open('oracle/08b_ords_reads.sql', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print('Handler 1 old code removed')
print('New file has', len(new_lines), 'lines')
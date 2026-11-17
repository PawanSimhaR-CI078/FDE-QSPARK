with open('oracle/08b_ords_reads.sql', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print('Total lines:', len(lines))

# Handler 4: remove old code after BEGIN qspark_r_revenue
# Remove from index 582 to 630 (generous range)
new_lines = lines[:582] + lines[630:]

with open('oracle/08b_ords_reads.sql', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print('Handler 4 old code removal attempted')
print('New file has', len(new_lines), 'lines')
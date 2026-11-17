with open('oracle/08b_ords_reads.sql', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print('Total lines:', len(lines))

# Remove handler 1 old code: indices 572-590
del lines[572:591]
print('Handler 1 removed, lines:', len(lines))

# Remove handler 2 old code: after handler 1 removal, it's at indices 575-588
del lines[575:589]
print('Handler 2 removed, lines:', len(lines))

# Remove handler 3 old code: after previous removals, at indices 600-614
del lines[600:615]
print('Handler 3 removed, lines:', len(lines))

# Remove handler 4 old code: after previous removals, at indices 620-652
del lines[620:653]
print('Handler 4 removed, lines:', len(lines))

# Remove handler 5 old code: at indices 655-658
del lines[655:659]
print('Handler 5 removed, lines:', len(lines))

with open('oracle/08b_ords_reads.sql', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print('All old code blocks removed')
print('Final file has', len(lines), 'lines')
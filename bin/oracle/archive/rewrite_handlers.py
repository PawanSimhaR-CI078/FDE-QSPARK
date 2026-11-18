with open('oracle/08b_ords_reads.sql', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the positions
overview_start = content.find("qspark_h('api/super-admin/analytics/overview'")
print('Overview starts at char index:', overview_start)

# Find system reads comment
sys_reads_char = content.find('system reads')
print('system reads at char index:', sys_reads_char)

# Build the new handler section
new_section = """  qspark_h('api/super-admin/analytics/overview', 'GET', q'!
BEGIN qspark_r_overview(:date_from, :date_to); END;!);

  qspark_h('api/super-admin/analytics/overtime', 'GET', q'!
BEGIN qspark_r_overtime(:actor_user_id); END;!);

  qspark_h('api/super-admin/analytics/floor-heatmap', 'GET', q'!
BEGIN qspark_r_heatmap(:actor_user_id); END;!);

  qspark_h('api/super-admin/analytics/revenue', 'GET', q'!
BEGIN qspark_r_revenue(:actor_user_id, :date_from, :date_to); END;!);

  qspark_h('api/system/status', 'GET', q'!
BEGIN qspark_r_status; END;!);"""

# Replace the section
new_content = content[:overview_start] + new_section + content[sys_reads_char:]

with open('oracle/08b_ords_reads.sql', 'w', encoding='utf-8') as f:
    f.write(new_content)

print('File rewritten with correct handler section')
print('New section length:', len(new_section))
print('Remaining content starts at:', len(content[:overview_start] + new_section))
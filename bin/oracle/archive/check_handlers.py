with open('oracle/08b_ords_reads.sql', 'r', encoding='utf-8') as f:
    content = f.read()

# Check the 3 remaining handlers
patterns = [
    "api/super-admin/analytics/floor-heatmap",
    "api/super-admin/analytics/revenue",
    "api/system/status"
]

for pattern in patterns:
    idx = content.find(pattern)
    if idx >= 0:
        start = max(0, idx)
        end = min(len(content), idx + 100)
        print(f'=== {pattern} ===')
        print(content[start:end])
        print()
    else:
        print(f'{pattern} NOT found')
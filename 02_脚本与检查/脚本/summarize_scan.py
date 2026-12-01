# -*- coding: utf-8 -*-
import json
d = json.load(open('scan_result.json', encoding='utf-8'))
lines = []
for f in d['files']:
    s = f"{f['path']} | {f['size_kb']}KB"
    if f.get('pages'):
        s += f" | {f['pages']}p"
    lines.append(s)
    if 'sheets' in f:
        for sh in f['sheets']:
            head = sh['head'][0] if sh['head'] else []
            h = ' / '.join([x for x in head if x][:10])
            lines.append(f"    [{sh['name']}] {sh['max_row']}x{sh['max_col']} :: {h}")
    elif f.get('head'):
        lines.append('    ' + f['head'][:180].replace('\n', ' '))
open('scan_summary.txt', 'w', encoding='utf-8').write('\n'.join(lines))
print('lines', len(lines))

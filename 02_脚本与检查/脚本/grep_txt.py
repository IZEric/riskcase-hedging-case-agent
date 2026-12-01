# -*- coding: utf-8 -*-
import re, sys, os
sys.stdout.reconfigure(encoding='utf-8')

def show(f, pat, n=3, w=200):
    p = f if os.path.exists(f) else os.path.join('_txt_ar', f)
    if not os.path.exists(p):
        p = os.path.join('_txt', f)
    if not os.path.exists(p):
        print('## MISSING', f); return
    t = open(p, encoding='utf-8').read()
    print('##', f, len(t))
    hits = list(re.finditer(pat, t))[:n]
    if not hits:
        print('   (no match for %s)' % pat)
    for m in hits:
        print('   ...', t[max(0, m.start()-w):m.end()+w].replace('\n', ' '), '...')
    print()

if __name__ == '__main__':
    f = sys.argv[1]
    for pat in sys.argv[2:]:
        show(f, pat)

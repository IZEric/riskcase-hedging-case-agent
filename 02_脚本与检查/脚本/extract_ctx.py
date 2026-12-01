# -*- coding: utf-8 -*-
import sys, os, re, json, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdftext

KW = ['碳酸锂', '广州期货交易所', '广期所', '套期保值', '保证金', '交易品种', '额度', '制度']

def ctx(txt, kw, w=90, limit=4):
    out = []
    for m in re.finditer(re.escape(kw), txt):
        s = max(0, m.start() - w); e = min(len(txt), m.end() + w)
        out.append(txt[s:e].replace('\n', ' '))
        if len(out) >= limit:
            break
    return out

def main():
    jobs = json.load(open(sys.argv[1], encoding='utf-8'))
    outdir = sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    for j in jobs:
        name, url = j['name'], j['url']
        try:
            data = pdftext.load_bytes(url)
            objs = pdftext.parse_objects(data)
            txt = pdftext.extract_text(objs)
            txt = pdftext.compact(txt)
        except Exception as e:
            print('=== %s FAILED %s' % (name, e)); continue
        fp = os.path.join(outdir, re.sub(r'[^\w\u4e00-\u9fff\-]+', '_', name) + '.txt')
        with open(fp, 'w', encoding='utf-8') as f:
            f.write(txt)
        print('=== %s | chars=%d | %s' % (name, len(txt), url))
        for kw in KW:
            hits = ctx(txt, kw, 80, 2)
            if hits:
                print('  [%s] %s' % (kw, ' /// '.join(hits)))
        print()

if __name__ == '__main__':
    main()

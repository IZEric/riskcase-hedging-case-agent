# -*- coding: utf-8 -*-
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdftext

PATS = ['碳酸鋰', '碳酸锂', '套期', '衍生金融工具', '衍生工具', '對沖', '对冲',
        '廣州期貨', '广州期货', '商品期貨', '商品期货', '套期會計', '套期会计',
        '期貨合約', '期货合约',
        'lithium carbonate', 'hedg', 'Hedg', 'Guangzhou Futures', 'derivative financial',
        'Derivative financial', 'commodity futures', 'Commodity futures', 'forward']

def main():
    jobs = json.load(open(sys.argv[1], encoding='utf-8'))
    outdir = sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    for j in jobs:
        name, url = j['name'], j['url']
        fp = os.path.join(outdir, re.sub(r'[^\w\u4e00-\u9fff\-]+', '_', name) + '.txt')
        if os.path.exists(fp) and os.path.getsize(fp) > 1000:
            txt = open(fp, encoding='utf-8').read()
        else:
            try:
                data = pdftext.load_bytes(url)
                objs = pdftext.parse_objects(data)
                txt = pdftext.compact(pdftext.extract_text(objs))
            except Exception as e:
                print('=== %s FAILED %s' % (name, e))
                continue
            open(fp, 'w', encoding='utf-8').write(txt)
        print('=== %s | chars=%d' % (name, len(txt)))
        for p in PATS:
            idxs = [m.start() for m in re.finditer(re.escape(p), txt)][:3]
            if idxs:
                for i in idxs:
                    print('  [%s] ...%s...' % (p, txt[max(0, i-70):i+90].replace('\n', ' ')))
        print()

if __name__ == '__main__':
    main()

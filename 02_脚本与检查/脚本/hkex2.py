# -*- coding: utf-8 -*-
import urllib.request, urllib.parse, json, sys, re

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

def get(url):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=60).read()

def stock_id(name):
    u = ('https://www1.hkexnews.hk/search/prefix.do?callback=cb&lang=ZH&type=A'
         '&name=%s&market=SEHK' % urllib.parse.quote(str(name)))
    raw = get(u).decode('utf-8', 'ignore')
    m = re.search(r'"stockId":(\d+),"code":"([^"]+)","name":"([^"]+)"', raw)
    return (int(m.group(1)), m.group(2), m.group(3)) if m else None

def search(sid, frm='20230101', to='20261231', rows=1000):
    u = ('https://www1.hkexnews.hk/search/titleSearchServlet.do?sortDir=0&sortByOptions=DateTime'
         '&category=0&market=SEHK&stockId=%d&documentType=-1&fromDate=%s&toDate=%s'
         '&title=&searchType=1&t1code=-1&t2Gcode=-1&t2code=-1&rowRange=%d&lang=ZH'
         % (sid, frm, to, rows))
    raw = get(u).decode('utf-8', 'ignore')
    return json.loads(raw)

if __name__ == '__main__':
    for code in sys.argv[1:]:
        info = stock_id(code)
        print('##', code, info)
        if not info:
            continue
        sid = info[0]
        j = search(sid)
        print('   total records:', j.get('recordCnt'))
        for r in j.get('result', []):
            t = re.sub(r'<[^>]+>', '', r.get('TITLE', ''))
            if any(k in t for k in ('套期', '對沖', '期货', '期貨', '衍生', '商品')):
                print('   ', r.get('DATE_TIME'), '|', t, '|',
                      'https://www1.hkexnews.hk' + r.get('FILE_LINK', ''))

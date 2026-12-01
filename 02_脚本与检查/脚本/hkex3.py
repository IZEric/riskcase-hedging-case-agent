# -*- coding: utf-8 -*-
import urllib.request, urllib.parse, re, json, sys

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode('utf-8', 'ignore')

def sid_of(code):
    p = get('https://www1.hkexnews.hk/search/prefix.do?callback=cb&lang=ZH&type=A&name=%s&market=SEHK'
            % urllib.parse.quote(str(code)))
    m = re.search(r'"stockId":(\d+)', p)
    n = re.search(r'"name":"([^"]+)"', p)
    return (int(m.group(1)), n.group(1)) if m else (None, None)

def search(sid, frm='20230101', to='20261231', rows=1000, kw=''):
    u = ('https://www1.hkexnews.hk/search/titleSearchServlet.do?sortDir=0&sortByOptions=DateTime'
         '&category=0&market=SEHK&stockId=%d&documentType=-1&fromDate=%s&toDate=%s'
         '&title=%s&searchType=1&t1code=-2&t2Gcode=-2&t2code=-2&rowRange=%d&lang=ZH'
         % (sid, frm, to, urllib.parse.quote(kw), rows))
    return json.loads(get(u))

if __name__ == '__main__':
    for code in sys.argv[1:]:
        sid, name = sid_of(code)
        print('##', code, name, sid)
        if not sid:
            continue
        j = search(sid)
        print('   recordCnt=', j.get('recordCnt'))
        res = j.get('result') or []
        if isinstance(res, str):
            res = json.loads(res)
        for r in res:
            t = re.sub(r'<[^>]+>', '', r.get('TITLE', ''))
            if any(k in t for k in ('套期', '對沖', '期货', '期貨', '衍生', '商品', '對沖')):
                print('   ', r.get('DATE_TIME'), '|', t, '|',
                      'https://www1.hkexnews.hk' + (r.get('FILE_LINK') or ''))
        print('   titles sample:', [re.sub(r'<[^>]+>', '', x.get('TITLE', '')) for x in res[:5]])

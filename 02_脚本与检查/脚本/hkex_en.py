# -*- coding: utf-8 -*-
import urllib.request, urllib.parse, re, json, sys

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode('utf-8', 'ignore')

def sid_of(code):
    p = get('https://www1.hkexnews.hk/search/prefix.do?callback=cb&lang=EN&type=A&name=%s&market=SEHK'
            % urllib.parse.quote(str(code)))
    m = re.search(r'"stockId":(\d+)', p)
    n = re.search(r'"name":"([^"]+)"', p)
    return (int(m.group(1)), n.group(1)) if m else (None, None)

def search_en(sid, frm='20230101', to='20261231', rows=1000):
    u = ('https://www1.hkexnews.hk/search/titleSearchServlet.do?sortDir=0&sortByOptions=DateTime'
         '&category=0&market=SEHK&stockId=%d&documentType=-1&fromDate=%s&toDate=%s'
         '&title=&searchType=1&t1code=-2&t2Gcode=-2&t2code=-2&rowRange=%d&lang=EN'
         % (sid, frm, to, rows))
    j = json.loads(get(u))
    res = j.get('result') or []
    if isinstance(res, str):
        res = json.loads(res)
    return res

if __name__ == '__main__':
    for code in sys.argv[1:]:
        sid, name = sid_of(code)
        print('##', code, name, sid)
        for r in search_en(sid):
            t = re.sub(r'<[^>]+>', '', r.get('TITLE', ''))
            if re.search(r'Annual Report|Interim Report|Hedg|Derivative|Futures', t, re.I):
                print('   ', r.get('DATE_TIME'), '|', t, '|',
                      'https://www1.hkexnews.hk' + (r.get('FILE_LINK') or ''))

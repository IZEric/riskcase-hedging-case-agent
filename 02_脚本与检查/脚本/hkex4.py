# -*- coding: utf-8 -*-
import urllib.request, urllib.parse, json, sys

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode('utf-8', 'ignore')

variants = [
    dict(sortDir=0, sortByOptions='DateTime', category=0, market='SEHK', stockId=7609, documentType=-1,
         fromDate='20260101', toDate='20261231', title='', searchType=1, t1code=40000,
         t2Gcode=-2, t2code=-2, rowRange=20, lang='ZH'),
    dict(sortDir=0, sortByOptions='DateTime', category=0, market='SEHK', stockId=7609, documentType=-1,
         fromDate='20260101', toDate='20261231', title='', searchType=0, t1code=-2,
         t2Gcode=-2, t2code=-2, rowRange=20, lang='ZH'),
]

for v in variants:
    u = 'https://www1.hkexnews.hk/search/titleSearchServlet.do?' + urllib.parse.urlencode(v)
    try:
        r = get(u)
        print(v.get('t1code'), v.get('t2Gcode'), '->', r[:300])
    except Exception as e:
        print('ERR', e)

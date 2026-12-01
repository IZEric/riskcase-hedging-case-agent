# -*- coding: utf-8 -*-
import urllib.request, urllib.parse, re, json, sys
sys.path.insert(0, '.')
from hkex3 import sid_of, search, get

if __name__ == '__main__':
    for code in sys.argv[1:]:
        sid, name = sid_of(code)
        print('##', code, name, sid)
        j = search(sid)
        res = j.get('result') or []
        if isinstance(res, str):
            res = json.loads(res)
        for r in res:
            t = re.sub(r'<[^>]+>', '', r.get('TITLE', ''))
            if any(k in t for k in ('年報', '年度報告', '中期報告', '環境、社會')):
                print('   ', r.get('DATE_TIME'), '|', t, '|',
                      'https://www1.hkexnews.hk' + (r.get('FILE_LINK') or ''))

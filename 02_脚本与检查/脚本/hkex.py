# -*- coding: utf-8 -*-
import urllib.request, urllib.parse, json, sys

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

def get(url):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=60).read()

def prefix(name):
    u = ('https://www1.hkexnews.hk/search/prefix.do?callback=callback&lang=ZH&type=A'
         '&name=%s&market=SEHK' % urllib.parse.quote(str(name)))
    raw = get(u).decode('utf-8', 'ignore')
    print(raw[:2000])

if __name__ == '__main__':
    prefix(sys.argv[1] if len(sys.argv) > 1 else '03931')

# -*- coding: utf-8 -*-
"""Minimal pure-python PDF text extractor for cninfo announcement PDFs.
No third-party deps. Handles FlateDecode, Type0/Identity-H with ToUnicode CMaps.
Usage: python pdftext.py <pdf_path_or_url> [outfile]
"""
import sys, re, zlib, io, os

OBJ_RE = re.compile(rb'(\d+)\s+(\d+)\s+obj\b')

def load_bytes(arg):
    if arg.startswith('http://') or arg.startswith('https://'):
        import urllib.request
        req = urllib.request.Request(arg, headers={'User-Agent': 'Mozilla/5.0'})
        return urllib.request.urlopen(req, timeout=60).read()
    with open(arg, 'rb') as f:
        return f.read()

def parse_objects(data):
    objs = {}
    for m in OBJ_RE.finditer(data):
        num = int(m.group(1))
        start = m.end()
        e = data.find(b'endobj', start)
        if e < 0:
            e = len(data)
        body = data[start:e]
        sm = re.search(rb'\bstream\r?\n', body)
        if sm:
            dct = body[:sm.start()]
            sstart = sm.end()
            em = body.find(b'endstream', sstart)
            raw = body[sstart:em] if em >= 0 else body[sstart:]
            raw = raw.rstrip(b'\r\n')
            raw = re.sub(rb'\r?\n$', b'', raw)
            objs[num] = {'dict': dct, 'raw': raw}
        else:
            objs[num] = {'dict': body, 'raw': None}
    return objs

def decode_stream(o):
    if o['raw'] is None:
        return None
    raw = o['raw']
    d = o['dict']
    if b'FlateDecode' in d:
        try:
            return zlib.decompress(raw)
        except Exception:
            try:
                return zlib.decompressobj().decompress(raw)
            except Exception:
                return None
    return raw

def get_stream(objs, num):
    o = objs.get(num)
    if not o:
        return None
    if o.get('_decoded') is None:
        o['_decoded'] = decode_stream(o) or b''
    return o['_decoded']

def ref_of(dct, key):
    m = re.search(rb'/' + key + rb'\s+(\d+)\s+(\d+)\s+R', dct)
    return int(m.group(1)) if m else None

def parse_tounicode(cmap):
    mapping = {}
    nbytes = 2
    cs = re.search(rb'begincodespacerange(.*?)endcodespacerange', cmap, re.S)
    if cs:
        m = re.search(rb'<([0-9A-Fa-f]+)>', cs.group(1))
        if m:
            nbytes = max(1, len(m.group(1)) // 2)
    for blk in re.findall(rb'beginbfchar(.*?)endbfchar', cmap, re.S):
        for src, dst in re.findall(rb'<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>', blk):
            code = int(src, 16)
            mapping[code] = dst
    for blk in re.findall(rb'beginbfrange(.*?)endbfrange', cmap, re.S):
        # <lo> <hi> <dst>
        for lo, hi, dst in re.findall(rb'<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>', blk):
            lo_i, hi_i = int(lo, 16), int(hi, 16)
            base = int(dst, 16)
            if hi_i - lo_i > 65535:
                continue
            for k in range(lo_i, hi_i + 1):
                v = base + (k - lo_i)
                mapping[k] = ('%04X' % v).encode()
        # <lo> <hi> [ <d1> <d2> ... ]
        for lo, hi, arr in re.findall(rb'<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*\[(.*?)\]', blk, re.S):
            lo_i = int(lo, 16)
            items = re.findall(rb'<([0-9A-Fa-f]+)>', arr)
            for i, it in enumerate(items):
                mapping[lo_i + i] = it
    return mapping, nbytes

def hex_to_str(h, mapping, nbytes):
    try:
        b = bytes.fromhex(h.decode())
    except Exception:
        return ''
    out = []
    if nbytes == 2:
        for i in range(0, len(b) - 1, 2):
            code = (b[i] << 8) | b[i + 1]
            v = mapping.get(code)
            out.append(cmap_val(v) if v else '')
    else:
        for ch in b:
            v = mapping.get(ch)
            out.append(cmap_val(v) if v else (chr(ch) if 32 <= ch < 127 else ''))
    return ''.join(out)

def cmap_val(v):
    try:
        return bytes.fromhex(v.decode()).decode('utf-16-be', 'ignore')
    except Exception:
        return ''

def page_resources(objs, pnum):
    d = objs[pnum]['dict']
    r = ref_of(d, b'Resources')
    if r:
        return objs.get(r, {}).get('dict', b'')
    m = re.search(rb'/Resources\s*<<', d)
    if m:
        # naive brace matching
        i = m.end() - 2
        depth = 0
        out = b''
        for j in range(i, len(d)):
            c = d[j:j+1]
            if c == b'<':
                depth += 1
            elif c == b'>':
                depth -= 1
                if depth == 0:
                    out = d[i:j+1]
                    break
        return out
    return b''

def font_map(objs, res):
    fonts = {}
    m = re.search(rb'/Font\s*<<(.*?)>>', res, re.S)
    sub = m.group(1) if m else None
    if m is None:
        fr = ref_of(res, b'Font')
        if fr:
            sub = objs.get(fr, {}).get('dict', b'')
    if not sub:
        return fonts
    for name, num in re.findall(rb'/(\w+)\s+(\d+)\s+\d+\s+R', sub):
        fonts[name.decode()] = int(num)
    return fonts

def content_refs(objs, pnum):
    d = objs[pnum]['dict']
    m = re.search(rb'/Contents\s+(\d+)\s+\d+\s+R', d)
    if m:
        return [int(m.group(1))]
    m = re.search(rb'/Contents\s*\[(.*?)\]', d, re.S)
    if m:
        return [int(x) for x in re.findall(rb'(\d+)\s+\d+\s+R', m.group(1))]
    return []

TOKEN_RE = re.compile(rb'/([A-Za-z0-9#\-\+\._]+)\s+[-\d\.]+\s+Tf|<([0-9A-Fa-f\s]*)>|\(((?:[^()\\]|\\.)*)\)|(TJ|Tj|Td|TD|T\*|Tm|ET|BT|\[|\])')

def lit_decode(b, mapping, nbytes):
    if mapping and nbytes == 2 and len(b) >= 2:
        return hex_to_str(b.hex().upper().encode(), mapping, 2)
    s = b.replace(b'\\(', b'(').replace(b'\\)', b')').replace(b'\\\\', b'\\')
    if mapping:
        return ''.join(cmap_val(mapping[c]) if c in mapping else '' for c in b)
    return s.decode('latin-1', 'ignore')

def extract_text(objs):
    pages = [n for n, o in objs.items()
             if re.search(rb'/Type\s*/Page\b(?!s)', o['dict'])]
    pages.sort()
    chunks = []
    for p in pages:
        res = page_resources(objs, p)
        fmap = font_map(objs, res)
        cmaps = {}
        type0 = {}
        for name, fnum in fmap.items():
            fd = objs.get(fnum, {}).get('dict', b'')
            type0[name] = b'/Type0' in fd
            tu = ref_of(fd, b'ToUnicode')
            if tu:
                cm = get_stream(objs, tu)
                if cm:
                    cmaps[name] = parse_tounicode(cm)
        for cnum in content_refs(objs, p):
            cs = get_stream(objs, cnum)
            if not cs:
                continue
            cur = None
            buf = []
            for m in TOKEN_RE.finditer(cs):
                if m.group(1):
                    cur = m.group(1).decode()
                elif m.group(2) is not None:
                    h = re.sub(rb'\s', b'', m.group(2))
                    if cur and cur in cmaps:
                        mp, nb = cmaps[cur]
                        buf.append(hex_to_str(h, mp, nb))
                    elif cur in type0 and type0[cur]:
                        buf.append('')
                    else:
                        buf.append(hex_to_str(h, {}, 1))
                elif m.group(3) is not None:
                    lit = m.group(3)
                    if cur and cur in cmaps:
                        mp, nb = cmaps[cur]
                        buf.append(lit_decode(lit, mp, nb))
                    elif cur in type0 and type0[cur]:
                        pass
                    else:
                        buf.append(lit_decode(lit, None, 1))
                elif m.group(4):
                    op = m.group(4)
                    if op in (b'Td', b'TD', b'T*', b'Tm', b'ET'):
                        buf.append('\n')
            chunks.append(''.join(buf))
    txt = '\n'.join(chunks)
    txt = re.sub(r'[ \t]+', ' ', txt)
    txt = re.sub(r'\n{3,}', '\n\n', txt)
    return txt

def compact(txt):
    lines = [l.strip() for l in txt.split('\n')]
    out = []
    for l in lines:
        if not l:
            continue
        out.append(l)
    s = ''.join(out)
    for junk in ('en-US', 'zh-CN', 'ja-JP'):
        s = s.replace(junk, '')
    return s

def main():
    arg = sys.argv[1]
    data = load_bytes(arg)
    objs = parse_objects(data)
    txt = extract_text(objs)
    if '--compact' in sys.argv:
        txt = compact(txt)
    out = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else None
    if out:
        with open(out, 'w', encoding='utf-8') as f:
            f.write(txt)
        print('chars=%d -> %s' % (len(txt), out))
    else:
        sys.stdout.reconfigure(encoding='utf-8')
        print(txt)

if __name__ == '__main__':
    main()

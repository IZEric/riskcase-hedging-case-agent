# -*- coding: utf-8 -*-
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path("RiskCase_检查_2026-11-11/RiskCase/01_原始资料/行情数据")
files = [
    "中国碳酸锂产量_年_2009-2025_2026-11-11.xlsx",
    "锂的碳酸盐_进出口_月行情_2015-01_2026-09_2026-11-11.xlsx",
]
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

def cell_value(c):
    t = c.attrib.get("t")
    if t == "inlineStr":
        node = c.find("m:is", NS)
        if node is not None:
            return "".join(x.text or "" for x in node.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"))
        return ""
    v = c.find("m:v", NS)
    if v is not None and v.text is not None:
        return v.text
    return ""

for fn in files:
    p = ROOT / fn
    print("=" * 100)
    print(fn)
    z = zipfile.ZipFile(p)
    root = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    rows = root.findall(".//m:sheetData/m:row", NS)
    print("rows", len(rows))
    shown = 0
    for row in rows:
        vals = []
        for c in row.findall("m:c", NS):
            v = cell_value(c)
            if v:
                vals.append(f"{c.attrib.get('r')}={v[:40]}")
        if vals:
            print("  " + " | ".join(vals[:10]))
            shown += 1
            if shown >= 35:
                break
    z.close()

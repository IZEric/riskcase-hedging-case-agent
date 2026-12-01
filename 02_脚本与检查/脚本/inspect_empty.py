# -*- coding: utf-8 -*-
import zipfile, re
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path("RiskCase_检查_2026-11-11/RiskCase/01_原始资料/行情数据")
files = [
    "中国碳酸锂产量_年_2009-2025_2026-11-11.xlsx",
    "锂的碳酸盐_进出口_月行情_2015-01_2026-09_2026-11-11.xlsx",
]

for fn in files:
    p = ROOT / fn
    print("=" * 100)
    print(fn, p.stat().st_size, "bytes")
    z = zipfile.ZipFile(p)
    names = z.namelist()
    for n in names:
        if any(k in n for k in ["workbook.xml", "worksheets/", "pivot", "external", "query", "drawing", "media", "sharedStrings"]):
            print("  ", n, z.getinfo(n).file_size)
    # workbook sheets
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
          "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    sheets = wb.findall(".//m:sheets/m:sheet", ns)
    print("  sheets:", [(s.attrib.get("name"), s.attrib.get("{%s}id" % ns["r"]), s.attrib.get("state")) for s in sheets])
    # each sheet dimension and first rows
    for n in names:
        if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"):
            root = ET.fromstring(z.read(n))
            dim = root.find(".//m:dimension", ns)
            rows = root.findall(".//m:sheetData/m:row", ns)
            print(f"  {n}: dimension={dim.attrib.get('ref') if dim is not None else None}, rows={len(rows)}")
            for row in rows[:5]:
                cells = []
                for c in row.findall("m:c", ns):
                    v = c.find("m:v", ns)
                    cells.append(f"{c.attrib.get('r')}={v.text if v is not None else ''}")
                print("     ", " | ".join(cells[:8]))
    # shared strings
    if "xl/sharedStrings.xml" in names:
        ss = ET.fromstring(z.read("xl/sharedStrings.xml"))
        print("  sharedStrings count:", len(ss.findall("m:si", ns)))
    z.close()

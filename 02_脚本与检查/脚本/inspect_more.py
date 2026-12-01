# -*- coding: utf-8 -*-
from openpyxl import load_workbook
from pathlib import Path
import zipfile, re
import xml.etree.ElementTree as ET

ROOT = Path("RiskCase_检查_2026-11-11/RiskCase")
files = [
    r"01_原始资料\行情数据\碳酸锂现货（电池级）_隆众咨询_中国-四川市场-市场价(主流价)_2026-11-09.xlsx",
    r"01_原始资料\行情数据\宏观_LPR-SHIBOR-CNY-国债_2021-01-01_2026_11-10_2026-11-10.xlsx",
]
out = []
for rel in files:
    p = ROOT / rel
    out.append("=" * 100)
    out.append(rel)
    wb = load_workbook(p, read_only=True, data_only=True)
    for ws in wb.worksheets:
        out.append(f"SHEET [{ws.title}] {ws.max_row}x{ws.max_column}")
        count = 0
        for i, row in enumerate(ws.iter_rows(min_row=1, max_row=60, max_col=8, values_only=True), start=1):
            vals = [("" if v is None else str(v).replace("\n", " ").strip()[:45]) for v in row]
            if any(vals):
                out.append(f"  r{i}: " + " | ".join(vals))
                count += 1
                if count >= 20:
                    break
        if count == 0:
            out.append("  (no non-empty rows in first 60)")
    wb.close()

# Parse options xlsx XML
opt = ROOT / r"01_原始资料\行情数据\广期所全部期权_2026-11-10.xlsx"
out.append("=" * 100)
out.append(str(opt))
try:
    z = zipfile.ZipFile(opt)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        root = ET.fromstring(z.read("xl/sharedStrings.xml"))
        ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        for si in root.findall("m:si", ns):
            texts = [t.text or "" for t in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")]
            shared.append("".join(texts))
    sheet = z.read("xl/worksheets/sheet1.xml")
    root = ET.fromstring(sheet)
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    rows = root.findall(".//m:sheetData/m:row", ns)
    out.append(f"rows={len(rows)}, shared={len(shared)}")
    for row in rows[:15]:
        cells = []
        for c in row.findall("m:c", ns):
            r = c.attrib.get("r", "")
            t = c.attrib.get("t", "")
            v = c.find("m:v", ns)
            val = v.text if v is not None else ""
            if t == "s" and val.isdigit():
                idx = int(val)
                val = shared[idx] if idx < len(shared) else val
            cells.append(f"{r}={val[:30]}")
        out.append("  " + " | ".join(cells))
except Exception as e:
    out.append("ERR " + repr(e))

Path("more_inspect.txt").write_text("\n".join(out), encoding="utf-8")
print("written", len(out))

# -*- coding: utf-8 -*-
import os, json, sys
from pathlib import Path

ROOT = Path("RiskCase_检查_2026-11-11")
out = {"root": str(ROOT.resolve()), "files": [], "summary": {"count": 0, "total_mb": 0.0, "exts": {}}}

def cellstr(v):
    if v is None:
        return ""
    s = str(v).replace("\n", " ").strip()
    return s[:60]

for p in sorted(ROOT.rglob("*")):
    if not p.is_file():
        continue
    rel = str(p.relative_to(ROOT))
    size = p.stat().st_size
    ext = p.suffix.lower()
    item = {"path": rel, "size_kb": round(size/1024, 1), "ext": ext}
    out["summary"]["count"] += 1
    out["summary"]["total_mb"] += size/1024/1024
    out["summary"]["exts"][ext] = out["summary"]["exts"].get(ext, 0) + 1
    try:
        if ext in (".xlsx", ".xlsm"):
            from openpyxl import load_workbook
            wb = load_workbook(p, read_only=True, data_only=True)
            item["sheets"] = []
            for ws in wb.worksheets[:6]:
                rows = []
                for i, row in enumerate(ws.iter_rows(min_row=1, max_row=3, max_col=16, values_only=True)):
                    rows.append([cellstr(v) for v in row])
                    if i >= 2:
                        break
                item["sheets"].append({"name": ws.title, "max_row": ws.max_row, "max_col": ws.max_column, "head": rows})
            wb.close()
        elif ext in (".csv", ".txt", ".md"):
            raw = p.read_bytes()[:4000]
            text = None
            for enc in ("utf-8-sig", "utf-8", "gb18030"):
                try:
                    text = raw.decode(enc)
                    break
                except Exception:
                    continue
            item["head"] = (text or "")[:500].replace("\n", " | ")
        elif ext == ".pdf":
            try:
                from pypdf import PdfReader
                item["pages"] = len(PdfReader(str(p)).pages)
            except Exception:
                item["pages"] = None
    except Exception as e:
        item["error"] = repr(e)
    out["files"].append(item)

out["summary"]["total_mb"] = round(out["summary"]["total_mb"], 2)
Path("scan_result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("files:", out["summary"]["count"], "total_mb:", out["summary"]["total_mb"], "exts:", out["summary"]["exts"])

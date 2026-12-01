# -*- coding: utf-8 -*-
from openpyxl import load_workbook
from pathlib import Path

ROOT = Path("RiskCase_检查_2026-11-11/RiskCase")

files = [
    r"01_原始资料\定期报告\301358_主要供应商与客户_2021-2025_2026-11-09.xlsx",
    r"01_原始资料\定期报告\301358_财务摘要_2021-2025_2026-11-08.xlsx",
    r"01_原始资料\定期报告\301358_主营构成（按项目）_2021-2025_2026-11-08.xlsx",
    r"01_原始资料\行情数据\广期所全部期权_2026-11-10.xlsx",
    r"01_原始资料\行情数据\中国碳酸锂产量_年_2009-2025_2026-11-11.xlsx",
    r"01_原始资料\行情数据\锂的碳酸盐_进出口_月行情_2015-01_2026-09_2026-11-11.xlsx",
    r"01_原始资料\行情数据\碳酸锂现货（电池级）_隆众咨询_中国-四川市场-市场价(主流价)_2026-11-09.xlsx",
    r"01_原始资料\行情数据\宏观_LPR-SHIBOR-CNY-国债_2021-01-01_2026_11-10_2026-11-10.xlsx",
    r"01_原始资料\行情数据\LC.GFE_日行情_主力连续_2023-07-21_2026-11-09_2026_11_09.xlsx",
    r"01_原始资料\行情数据\商品报价列表_2026-11-08.xlsx",
]

def s(v):
    if v is None:
        return ""
    x = str(v).replace("\n", " ").strip()
    return x[:40]

out = []
for rel in files:
    p = ROOT / rel
    out.append("=" * 100)
    out.append(rel)
    if not p.exists():
        out.append("  MISSING")
        continue
    try:
        wb = load_workbook(p, read_only=True, data_only=True)
    except Exception as e:
        out.append("  ERR " + repr(e))
        continue
    for ws in wb.worksheets:
        out.append(f"  SHEET [{ws.title}] {ws.max_row}x{ws.max_column}")
        for i, row in enumerate(ws.iter_rows(min_row=1, max_row=10, max_col=14, values_only=True)):
            vals = [s(v) for v in row]
            if not any(vals):
                out.append(f"    r{i+1}: (empty)")
            else:
                out.append(f"    r{i+1}: " + " | ".join(vals))
    wb.close()

Path("key_inspect.txt").write_text("\n".join(out), encoding="utf-8")
print("written", len(out))

# -*- coding: utf-8 -*-
"""转录核对：每家按年度汇总授权上限/制度/工具/持仓线索，输出紧凑核对表。"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "02_脚本与检查"))
from cg_transcribe_2026_12_26 import extract  # noqa: E402
import cg_transcribe_2026_12_26 as T  # noqa: E402

RAW = T.RAW_DIR
OUT = Path(r"C:/temp-demo/cg_review.txt")

lines = []
for f in sorted(RAW.glob("*.json")):
    if f.name.startswith("_"):
        continue
    cid = f.stem
    raw = json.loads(f.read_text(encoding="utf-8"))
    rows = extract(raw.get("items") or [])
    lines.append(f"===== {cid} ({len(rows)} 条) =====")
    # 按年度归并：取“专项报告/授权公告”里的最高合约价值上限
    by_year = defaultdict(list)
    for r in rows:
        yrs = r["years_mentioned"] or ["?"]
        for y in yrs:
            by_year[y].append(r)
    for y in sorted(by_year):
        rows_y = by_year[y]
        contract = [r["contract_cap_yi"] for r in rows_y if r["contract_cap_yi"]]
        margin = [r["margin_cap_yi"] for r in rows_y if r["margin_cap_yi"]]
        anycaps = sorted({c for r in rows_y for c in r["any_caps_yi"]})
        inst = sorted({i for r in rows_y for i in r["instruments"]})
        sysd = any(r["has_system"] for r in rows_y)
        titles = [r["title"].split(":")[-1][:30] for r in rows_y][:3]
        lines.append(
            f"  {y}年度 | 合约上限={contract or '—'} | 保证金上限={margin or '—'} "
            f"| 全部额度={anycaps} | 工具={inst or '—'} | 制度={'有' if sysd else '—'}")
        for t in titles:
            lines.append(f"      · {t}")
    lines.append("")

OUT.write_text("\n".join(lines), encoding="utf-8")
print("written", OUT, len(lines), "lines")

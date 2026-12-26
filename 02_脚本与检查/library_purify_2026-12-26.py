# -*- coding: utf-8 -*-
"""案例库纯净化 Step 3：删除仿真 C1/C2、登记真实保证金投入、档案级 REAL 重估。

动作（2026-12-26 负责人决定：案例库不含仿真数据）：
1. 5 家 derived_check 仿真 C1/C2 删除（derived_check 字段整体移除），
   C1/C2 无真实披露 → data_gaps 登记（不编造、不填 0）
2. 中伟股份真实保证金余额序列（公告"截至 XX-XX-XX 累计使用保证金余额"）
   → actual_margin_balance 字段（投入证据，非 C1 分子，口径注明）
3. 15 家档案 source_type 全部重估为 REAL：每家均有 WIND 真实财务序列 +
   公告转录；缺失字段以 null + data_gaps 表达，不再用整档 DEMO 标记
4. 万润 derived_check_source 同步删除
"""
import json
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "riskcase-app"
RAW = Path(__file__).resolve().parents[1] / "data_raw" / "cg_announcements"

SIM_C1C2 = ["688275.SH", "300014.SZ", "300750.SZ", "300919.SZ", "300207.SZ"]
RE_BAL_DATE = re.compile(
    r"截至([0-9]{4})年([0-9]{1,2})月([0-9]{1,2})日[^。]{0,80}?"
    r"(?:累计使用)?保证金余额[为约]?\s*([0-9][0-9,.]*)\s*(万元|亿元)")
RE_BAL_DATE2 = re.compile(
    r"截至([0-9]{4})年([0-9]{1,2})月([0-9]{1,2})日[^。]{0,80}?"
    r"(?:保证金余额|投资金额)[为约]?\s*([0-9][0-9,.]*)\s*(万元|亿元)")


def scan_margin(cid: str) -> list[dict]:
    """从公告原文扫"截至日期 + 保证金余额"句（真实投入证据）。"""
    p = RAW / f"{cid}.json"
    if not p.exists():
        return []
    raw = json.loads(p.read_text(encoding="utf-8"))
    out = []
    for it in raw.get("items") or []:
        c = it.get("content") or ""
        for m in RE_BAL_DATE.finditer(c) or RE_BAL_DATE2.finditer(c):
            y, mo, d, v, u = m.groups()
            val = float(v.replace(",", "")) * (1.0 if u == "亿元" else 1.0 / 10000.0)
            out.append({"as_of": f"{y}-{int(mo):02d}-{int(d):02d}",
                        "margin_balance_yi": round(val, 4),
                        "source": {"title": it.get("title", ""), "date": it.get("date")}})
    return out


def main():
    comp_path = APP / "data" / "companies.json"
    comps = json.loads(comp_path.read_text(encoding="utf-8"))
    report = []
    for c in comps["companies"]:
        cid = c["company_id"]
        # 1) 删仿真 C1/C2
        if "derived_check" in c:
            del c["derived_check"]
            c.setdefault("data_gaps", []).append(
                "C1/C2 仿真值已删除（2026-12-26 案例库纯净化）；期末持仓名义金额未披露，如实缺口，不填 0")
            report.append(f"{cid}: derived_check 仿真 C1/C2 已删除")
        # 2) 中伟保证金序列
        if cid == "300919.SZ":
            mb = scan_margin(cid)
            if mb:
                c["actual_margin_balance"] = {
                    "kind": "累计使用保证金余额（期末实际投入证据，非 C1 分子——保证金不等于名义金额，禁止换算）",
                    "series": mb,
                    "source_type": "REAL",
                }
                report.append(f"{cid}: 真实保证金余额 {len(mb)} 期入档")
        # 3) 档案级 REAL
        c["source_type"] = "REAL"
    comp_path.write_text(json.dumps(comps, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n".join(report))
    print(f"案例库 {len(comps['companies'])} 家档案全部重估为 REAL")


if __name__ == "__main__":
    main()

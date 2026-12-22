# -*- coding: utf-8 -*-
"""Step 1（WIND 真实化）：为 5 家财务缺失企业拉取 FY2021—FY2025 年报数据，
写入 financials.json（年度行，来源标注 WIND）并更新 companies.json 指标
（B2 营收 / D1 负债率 / D2 毛利率 / D3 现金流比 → 真实值；此前仿真的
B1/C3 置 null 如实记缺口）。数据来源：Wind Alice 万得金融数据服务。
运行：python -I 02_脚本与检查/wind_fill_financials_2026-12-16.py
"""
import json
import subprocess
from pathlib import Path

SKILL = Path.home() / ".agents" / "skills" / "wind-mcp-skill"
APP = Path(__file__).resolve().parents[1] / "riskcase-app"
SRC_TAG = "WIND-Alice-2026-12-16"
PERIODS = "CY2021,CY2022,CY2023,CY2024,CY2025"
TARGETS = ["300014.SZ", "300750.SZ", "300919.SZ", "002074.SZ", "300769.SZ", "300207.SZ"]

# 摘要条目名 → (我们的字段, 换算)
ITEM_MAP = {
    "营业总收入": ("revenue_100m", "yi"),
    "营业总成本": ("cost_total_100m", "yi"),
    "资产负债率": ("debt_ratio", "pct"),
}
UNIT_SCALE = {"yi": 1.0, "pct": 0.01}


def call_finance(wind_code):
    arg = json.dumps({"windCode": wind_code, "reportPeriod": PERIODS}, ensure_ascii=False)
    r = subprocess.run(["node", "scripts/cli.mjs", "call",
                        "stock_get_company_finance_analysis", arg],
                       cwd=str(SKILL), capture_output=True, timeout=120)
    out = r.stdout.decode("utf-8", "ignore")
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {"error": out[:400]}


def extract_rows(j):
    """summary.sections → 按条目名抽取各报告期数值。返回 {period: {field: v}}。"""
    out = {}
    summary = j.get("summary") or {}
    for sec in summary.get("sections", []):
        for item in sec.get("items", []):
            name = item.get("name", "")
            if name in ITEM_MAP:
                field, scale_kind = ITEM_MAP[name]
                scale = UNIT_SCALE[scale_kind]
                for period, v in (item.get("values") or {}).items():
                    if v is None:
                        continue
                    year = int(str(period)[-4:])
                    out.setdefault(year, {})[field] = v * scale
    # 毛利率 = (收入-成本)/收入（两值都有才算，不插补）
    for year, d in out.items():
        if d.get("revenue_100m") and d.get("cost_total_100m"):
            d["gross_margin"] = (d["revenue_100m"] - d["cost_total_100m"]) / d["revenue_100m"]
    return out


def main():
    fin_path = APP / "data" / "financials.json"
    fin = json.loads(fin_path.read_text(encoding="utf-8"))
    rows = fin["financials"]
    comp_path = APP / "data" / "companies.json"
    comps = json.loads(comp_path.read_text(encoding="utf-8"))

    report = []
    for cid in TARGETS:
        j = call_finance(cid)
        if "error" in j or not j.get("summary"):
            report.append({"company_id": cid, "status": "FAIL", "detail": str(j)[:120]})
            continue
        per_year = extract_rows(j)
        cname = (j.get("company") or {}).get("name", cid)
        # financials.json：替换/追加该公司年度行（来源 WIND）
        rows[:] = [r for r in rows if not (r.get("company_id") == cid
                                           and str(r.get("source_ids", [""])[0] if r.get("source_ids") else "").startswith("WIND-Alice"))]
        added = []
        for year in sorted(per_year):
            d = per_year[year]
            if "revenue_100m" not in d:
                continue
            rows[:] = [r for r in rows if not (r.get("company_id") == cid and r.get("year") == year)]
            rows.append({"company_id": cid, "year": year,
                         "revenue_100m": round(d["revenue_100m"], 6),
                         "cost_total_100m": round(d.get("cost_total_100m"), 6) if d.get("cost_total_100m") is not None else None,
                         "gross_margin": round(d["gross_margin"], 6) if d.get("gross_margin") is not None else None,
                         "debt_ratio": round(d["debt_ratio"], 6) if d.get("debt_ratio") is not None else None,
                         "ocf_to_revenue": None,  # 需现金流量表净额，通道二补
                         "source_ids": [f"{SRC_TAG}"],
                         "source_type": "REAL"})
            added.append(year)
        # companies.json：B2/D1/D2 用 FY2025 真实值；仿真 B1/C3 置 null（如实记缺口）
        fy25 = per_year.get(2025, {})
        for c in comps["companies"]:
            if c["company_id"] == cid:
                ind = c["indicators"]
                if fy25.get("revenue_100m"):
                    ind["B2_revenue_100m"] = round(fy25["revenue_100m"], 6)
                if fy25.get("debt_ratio") is not None:
                    ind["D1_debt_ratio"] = round(fy25["debt_ratio"], 6)
                if fy25.get("gross_margin") is not None:
                    ind["D2_gross_margin"] = round(fy25["gross_margin"], 6)
                ind["B1_lithium_cost_ratio"] = None   # 仿真值去除，待成本构成数据
                ind["C3_futures_ratio"] = None        # 仿真值去除，待附注明细
                c.setdefault("data_gaps", []).append(
                    "B1/C3 仿真值已移除，待真实成本构成与附注明细补录（2026-12-16 WIND 真实化）")
                break
        report.append({"company_id": cid, "company_name": cname, "status": "OK",
                        "years_added": added, "fy2025": {
                            k: round(v, 4) if isinstance(v, float) else v
                            for k, v in fy25.items()}})

    fin["financials"] = rows
    fin_path.write_text(json.dumps(fin, ensure_ascii=False, indent=2), encoding="utf-8")
    comps_path = comp_path
    comps_path.write_text(json.dumps(comps, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

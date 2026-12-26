# -*- coding: utf-8 -*-
"""案例库纯净化 Step 1：为 5 家单点仿真财务企业拉取 WIND FY2021-2025 真实年报序列。

目标企业：002407 多氟多 / 002805 丰元化学 / 300037 新宙邦 / 300432 富临精工 / 603906 龙蟠科技
（均为 A 股上市公司，WIND 财务分析接口有全序列）
写入 financials.json（REAL 行，来源 WIND-Alice-2026-12-26），并刷新 companies.json
的 FY2025 指标（B2/D1/D2）。模式与 wind_fill_financials_2026-12-16.py 一致。
"""
import json
import subprocess
from pathlib import Path

SKILL = Path.home() / ".agents" / "skills" / "wind-mcp-skill"
APP = Path(__file__).resolve().parents[1] / "riskcase-app"
SRC_TAG = "WIND-Alice-2026-12-26"
PERIODS = "CY2021,CY2022,CY2023,CY2024,CY2025"
TARGETS = ["002407.SZ", "002805.SZ", "300037.SZ", "300432.SZ", "603906.SH"]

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
    out = {}
    for sec in (j.get("summary") or {}).get("sections", []):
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
            report.append({"company_id": cid, "status": "FAIL", "detail": str(j)[:150]})
            continue
        per_year = extract_rows(j)
        cname = (j.get("company") or {}).get("name", cid)
        added = []
        for year in sorted(per_year):
            d = per_year[year]
            if "revenue_100m" not in d:
                continue
            # 覆盖该企业该年度的 DEMO 行
            rows[:] = [r for r in rows if not (r.get("company_id") == cid and r.get("year") == year)]
            rows.append({"company_id": cid, "year": year,
                         "revenue_100m": round(d["revenue_100m"], 6),
                         "cost_total_100m": round(d["cost_total_100m"], 6) if d.get("cost_total_100m") is not None else None,
                         "gross_margin": round(d["gross_margin"], 6) if d.get("gross_margin") is not None else None,
                         "debt_ratio": round(d["debt_ratio"], 6) if d.get("debt_ratio") is not None else None,
                         "ocf_to_revenue": None,  # 现金流量表通道未接，如实缺口
                         "source_ids": [SRC_TAG],
                         "source_type": "REAL"})
            added.append(year)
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
                break
        report.append({"company_id": cid, "company_name": cname, "status": "OK",
                       "years": added,
                       "fy2025_gm": round(fy25["gross_margin"], 4) if fy25.get("gross_margin") is not None else None})
    fin["financials"] = rows
    fin_path.write_text(json.dumps(fin, ensure_ascii=False, indent=2), encoding="utf-8")
    comp_path.write_text(json.dumps(comps, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

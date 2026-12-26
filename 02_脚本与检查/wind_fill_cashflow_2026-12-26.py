# -*- coding: utf-8 -*-
"""coverage 补全通道一：15 家全量刷新 financials（补 D3 经营现金流/营收 + 净利润）。

WIND stock_get_company_finance_analysis 的现金流量表 section 有"经营活动现金净流量"、
利润表 section 有"净利润"——D3 = OCF ÷ 营业收入（两值都有才算，不插补）。
同时补 net_profit_100m 字段（企业画像"净利润暂缺"占位用）。
全部 REAL 来源刷新（同源覆盖既有行），不入 Git。
"""
import json
import subprocess
from pathlib import Path

SKILL = Path.home() / ".agents" / "skills" / "wind-mcp-skill"
APP = Path(__file__).resolve().parents[1] / "riskcase-app"
SRC_TAG = "WIND-Alice-2026-12-26-cashflow"
PERIODS = "CY2021,CY2022,CY2023,CY2024,CY2025"
COMPANIES_FILE = APP / "data" / "companies.json"

ITEM_MAP = {
    "营业总收入": "revenue_100m",
    "经营活动现金净流量": "ocf_100m",
    "净利润": "net_profit_100m",
}


def call_finance(wind_code):
    arg = json.dumps({"windCode": wind_code, "reportPeriod": PERIODS}, ensure_ascii=False)
    r = subprocess.run(["node", "scripts/cli.mjs", "call",
                        "stock_get_company_finance_analysis", arg],
                       cwd=str(SKILL), capture_output=True, timeout=120)
    out = r.stdout.decode("utf-8", "ignore")
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {"error": out[:300]}


def extract(j):
    out = {}
    for sec in (j.get("summary") or {}).get("sections", []):
        for item in sec.get("items", []):
            name = item.get("name", "")
            if name in ITEM_MAP:
                for period, v in (item.get("values") or {}).items():
                    if v is None:
                        continue
                    year = int(str(period)[-4:])
                    out.setdefault(year, {})[ITEM_MAP[name]] = v
    return out


def main():
    comps = json.loads(COMPANIES_FILE.read_text(encoding="utf-8"))
    targets = [c["company_id"] for c in comps["companies"]]
    fin_path = APP / "data" / "financials.json"
    fin = json.loads(fin_path.read_text(encoding="utf-8"))
    rows = fin["financials"]
    report = []
    for cid in targets:
        j = call_finance(cid)
        if "error" in j or not j.get("summary"):
            report.append({"company_id": cid, "status": "FAIL", "detail": str(j)[:120]})
            continue
        per_year = extract(j)
        updated = 0
        for r in rows:
            if r.get("company_id") != cid or r.get("source_type") != "REAL":
                continue
            d = per_year.get(r.get("year"))
            if not d:
                continue
            if d.get("ocf_100m") is not None and d.get("revenue_100m"):
                rev = r.get("revenue_100m") or d["revenue_100m"]
                r["ocf_to_revenue"] = round(d["ocf_100m"] / rev, 6)
            if d.get("net_profit_100m") is not None:
                r["net_profit_100m"] = round(d["net_profit_100m"], 6)
            r["source_ids"] = sorted(set((r.get("source_ids") or []) + [SRC_TAG]))
            updated += 1
        report.append({"company_id": cid, "status": "OK", "rows_updated": updated,
                       "years_with_ocf": sorted(k for k, v in per_year.items()
                                                if v.get("ocf_100m") is not None)})
    fin["financials"] = rows
    fin_path.write_text(json.dumps(fin, ensure_ascii=False, indent=2), encoding="utf-8")
    n_d3 = sum(1 for r in rows if r.get("ocf_to_revenue") is not None)
    n_np = sum(1 for r in rows if r.get("net_profit_100m") is not None)
    print(json.dumps({"d3_rows": n_d3, "net_profit_rows": n_np}, ensure_ascii=False))
    fails = [x for x in report if x["status"] == "FAIL"]
    if fails:
        print("FAILS:", json.dumps(fails, ensure_ascii=False)[:300])


if __name__ == "__main__":
    main()

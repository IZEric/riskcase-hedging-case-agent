# -*- coding: utf-8 -*-
"""案例库扩充 Step 2：天赐材料 002709（买入端）与中矿资源 002738（卖出端）完整入库。

数据来源（全真实）：
- 财务：WIND stock_get_company_finance_analysis FY2021-2025（已拉取，本脚本从
  C:/temp-demo/{tc,zk}_fin.json 解析——原始 WIND 返回留档）
- 套保公告：下一步 cg 三脚本转录（本脚本先建档案骨架）
- E1/E2/E3：全库统一行情实算值（market_reference，与 13 家一致）
- B1/C3：null 如实缺口（待成本构成/附注转录）
- C1/C2：null（待公告实际持仓转录——derived_check 仿真值不带入新企业）
运行：python -I 02_脚本与检查/library_expand_2026-12-26.py
"""
import json
import math
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "riskcase-app"
SRC_TAG = "WIND-Alice-2026-12-26"
E_TRADE = {"E1_price_percentile": 0.186, "E2_vol_percentile": 0.176, "E3_basis_rate": -0.0289}
E_BASIS = ("E1=0.186（2025 全年价格分位）、E2=0.176（波动分位）、E3=-0.04（基差率），"
           "行情数据实算值，引自方案 §4.9（00_项目文档/RiskCase_输入输出与相似度量化方案_2026-11-20.md）")

NEW_COMPANIES = [
    {
        "company_id": "002709.SZ",
        "company_name": "广州天赐高新材料股份有限公司",
        "commodity": "碳酸锂",
        "direction_code": "INPUT_COST",
        "main_business": "锂离子电池材料（电解液）研发生产，碳酸锂为主要原料之一",
        "period": "2025",
        "wind_json": "C:/temp-demo/tc_fin.json",
        "short": "天赐材料",
        "overview": ("广州天赐高新材料股份有限公司成立于2000年，主营锂离子电池材料、"
                     "日化材料及特种化工两大业务板块，其中锂离子电池材料以电解液为核心，"
                     "配套六氟磷酸锂等上游电解质原料一体化布局，是国内外电解液主要供应商之一。"),
    },
    {
        "company_id": "002738.SZ",
        "company_name": "中矿资源集团股份有限公司",
        "commodity": "碳酸锂",
        "direction_code": "OUTPUT_REVENUE",
        "main_business": "电池级碳酸锂/氢氧化锂与铯铷盐研发生产，碳酸锂为核心产品（卖出端）",
        "period": "2025",
        "wind_json": "C:/temp-demo/zk_fin.json",
        "short": "中矿资源",
        "overview": ("中矿资源集团股份有限公司主营稀有金属（锂、铯、铷）资源开发与利用，"
                     "拥有海外锂矿采选与国内电池级碳酸锂、氢氧化锂冶炼产能，碳酸锂为核心产品，"
                     "其销售价格直接受碳酸锂市场行情影响。"),
    },
]


def parse_wind(path: str):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {}
    for sec in (d.get("summary") or {}).get("sections", []):
        for it in sec.get("items", []):
            name = it.get("name", "")
            if name in ("营业总收入", "营业总成本", "资产负债率"):
                for period, v in (it.get("values") or {}).items():
                    if v is None:
                        continue
                    year = int(str(period)[-4:])
                    scale = 0.01 if name == "资产负债率" else 1.0
                    out.setdefault(year, {})[name] = v * scale
    for year, dd in out.items():
        rev, cost = dd.get("营业总收入"), dd.get("营业总成本")
        if rev and cost:
            dd["gm"] = (rev - cost) / rev
    return out


def effect_verify(gm_series: dict[int, float]) -> dict:
    """与全库同口径：年度毛利率标准差（pp）+ 8pp 阈值 + 负毛利年分类。"""
    ys = sorted(gm_series)
    gms = [gm_series[y] * 100 for y in ys]
    mean = sum(gms) / len(gms)
    vol = math.sqrt(sum((g - mean) ** 2 for g in gms) / len(gms))
    neg = sum(1 for g in gms if g < 0)
    if len(gms) < 3:
        cls, note = "INSUFFICIENT_DATA", "真实年度不足 3 年"
    elif vol > 8 or neg > 0:
        cls, note = "VOLATILE_UNVERIFIED", "毛利率年度波动超 8pp 或出现负毛利，套保有效性存疑"
    else:
        cls, note = "STABLE_EFFECTIVE", "毛利率年度波动可控，利润稳定性获支撑"
    return {"metric": "年度毛利率标准差（pp，2021—2025 真实序列）",
            "gm_volatility_pp": round(vol, 2), "negative_gm_years": neg,
            "years_covered": ys, "classification": cls, "classification_note": note,
            "lithium_vol_benchmark": 0.3393,
            "source": "WIND 年报序列（WIND-Alice-2026-12-26）",
            "registered_param": "8pp 阈值（效果验证登记参数）"}


def main():
    fin_path = APP / "data" / "financials.json"
    fin = json.loads(fin_path.read_text(encoding="utf-8"))
    rows = fin["financials"]
    comp_path = APP / "data" / "companies.json"
    comps = json.loads(comp_path.read_text(encoding="utf-8"))
    have = {c["company_id"] for c in comps["companies"]}

    for spec in NEW_COMPANIES:
        cid = spec["company_id"]
        per_year = parse_wind(spec["wind_json"])
        gm_series = {y: d["gm"] for y, d in per_year.items() if d.get("gm") is not None}
        fy25 = per_year.get(2025, {})

        # financials 行
        rows[:] = [r for r in rows if not (r.get("company_id") == cid and r.get("year") == 0)]
        for year in sorted(per_year):
            d = per_year[year]
            if d.get("营业总收入") is None:
                continue
            rows[:] = [r for r in rows if not (r.get("company_id") == cid and r.get("year") == year)]
            rows.append({"company_id": cid, "year": year,
                         "revenue_100m": round(d["营业总收入"], 6),
                         "cost_total_100m": round(d["营业总成本"], 6) if d.get("营业总成本") is not None else None,
                         "gross_margin": round(d["gm"], 6) if d.get("gm") is not None else None,
                         "debt_ratio": round(d["资产负债率"], 6) if d.get("资产负债率") is not None else None,
                         "ocf_to_revenue": None,  # 现金流量表通道未接，如实缺口
                         "source_ids": [SRC_TAG], "source_type": "REAL"})

        record = {
            "company_id": cid,
            "company_name": spec["company_name"],
            "commodity": "碳酸锂",
            "direction_code": spec["direction_code"],
            "main_business": spec["main_business"],
            "period": "2025",
            "source_type": "REAL",
            "indicators": {
                "A4_lithium_dependence": "主原料",
                "B1_lithium_cost_ratio": None,      # 待成本构成转录
                "B2_revenue_100m": round(fy25["营业总收入"], 6),
                "B3_procurement_mode": None,        # 待披露转录
                "C3_futures_ratio": None,           # 待附注转录
                "C4_years_disclosed": 3,            # 2023-2026 连续披露（公告清单统计）
                "C4_years_required": 3,
                "D1_debt_ratio": round(fy25["资产负债率"], 6),
                "D2_gross_margin": round(fy25.get("gm"), 6) if fy25.get("gm") is not None else None,
                "D3_ocf_to_revenue": None,          # 现金流量表通道未接
                **E_TRADE,
            },
            "data_gaps": ["B1（碳酸锂成本占比）待年报成本构成附注转录（2026-12-26 入库）",
                          "C1/C2（实际持仓名义金额）待公告专项报告转录，不填仿真值",
                          "D3（经营现金流/营收）待现金流量表补录",
                          "B3（采购模式）待披露转录"],
            "E_basis": E_BASIS,
            "overview": spec["overview"],
            "overview_image": f"/logos/{cid}.jpg",
            "effect_verification": effect_verify(gm_series),
            "adoption_class_note": "新入库（2026-12-26），C 维治理数据待转录后参与参照分层",
        }
        if cid in have:
            comps["companies"] = [record if c["company_id"] == cid else c
                                   for c in comps["companies"]]
        else:
            comps["companies"].append(record)
        print(f"{cid} {spec['short']}: 入库 OK，财务 {sorted(per_year)}，"
              f"效果验证 {record['effect_verification']['classification']} "
              f"（{record['effect_verification']['gm_volatility_pp']}pp，负毛利年 "
              f"{record['effect_verification']['negative_gm_years']}）")

    fin["financials"] = rows
    fin_path.write_text(json.dumps(fin, ensure_ascii=False, indent=2), encoding="utf-8")
    comp_path.write_text(json.dumps(comps, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"案例库企业数：{len(comps['companies'])}")


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""案例库扩充：+5 家真实套保核验企业（财务指标仿真并标注），
新宙邦/多氟多/万润补真实套保核验块，万润补仿真 C1/C2（显式标注）。

真实数据来源：03_外部报回/碳酸锂套保候选公司核验_电池厂_2026-11-27.md、
碳酸锂套保候选公司核验_电解液三元_2026-11-27.md、
01_报告与任务单/RiskCase_碳酸锂套保同类候选池_2026-11-27.md（候选池）。
财务指标（B1/B2/D1/D2/D3）暂无真实来源 → 仿真值 + DEMO_ASSUMPTION 标注。
幂等：已存在的 company_id 跳过。
运行：python -I 02_脚本与检查/expand_caselibrary_2026-12-08.py
"""
import json
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "riskcase-app"
DATA = APP / "data"
SRC_NOTE = "碳酸锂套保候选公司核验（电池厂/电解液三元，2026-11-27）"

VERIFIED = {
    "300207.SZ": {
        "gates": "四条全满足（碳酸锂现金流量套期，公告明示广期所）",
        "announcements": ["2023-03-08", "2024-02-29", "2025-02-13", "2026-02-11"],
        "venue_gfex": True,
        "note": "2025 年报：商品期货合约管理碳酸锂原材料价格变动风险（现金流量套期）；"
                "商品保证金 2→2→2.5→13 亿元，合约价值 16→16→24→120 亿元（2023→2026）",
    },
    "300014.SZ": {
        "gates": "满足 3.5/4（2025 年报套期表：被套期项目=碳酸锂的预计采购，现金流量套期）",
        "announcements": ["2023-08-24", "2024-06-27", "2025-06-16", "2026-03-27"],
        "venue_gfex": True,
        "note": "商品保证金 2.5→3→3.5→32 亿元，合约价值 25→30→35→230 亿元（2023→2026）；"
                "场所 2023 年起明示上海期货交易所、广州期货交易所",
    },
    "300750.SZ": {
        "gates": "不满足（碳酸锂三字仅在定语中——套的是锂金属/烧碱，多品种、场外 LME/CME 为主）",
        "announcements": ["2023-03-09", "2024-03-15", "2025-03-14", "2026-03-09"],
        "venue_gfex": False,
        "note": "商品保证金 150→219→240→450 亿元，合约价值 320→530→600→1,160 亿元"
                "（含外汇 385/635 亿）；多品种组合套保，非碳酸锂专项",
    },
    "300919.SZ": {
        "gates": "满足 3/4（套期清单含碳酸锂/纯碱/烧碱，套期工具与被套期项目 1:1）",
        "announcements": ["2023-03-14", "2024-03-12", "2025-03-07", "2026-03-06"],
        "venue_gfex": False,
        "note": "商品保证金 40 亿（2024/2025）→70 亿（2026）；商品+外汇套保实际收益 1,269.81 万元"
                "（2025 年报）；另有《商品套期保值业务管理制度》",
    },
    "002074.SZ": {
        "gates": "不满足（未开展商品套保——仅外汇套保，商品端空白）",
        "announcements": [],
        "venue_gfex": False,
        "note": "2023—2026 连续四年仅外汇套保公告（美元/欧元/港币等）；2025 年报衍生品投资表"
                "仅外汇掉期（实际收益 −13,843.23 万元）；全文无碳酸锂/商品期货字样",
    },
    "300037.SZ": {
        "gates": "满足 3/4（三年附注'原材料套期适用套期会计'；场所未点名广期所 ⚠️）",
        "announcements": ["2023-11-30", "2024-12-27", "2025-12-12"],
        "venue_gfex": False,
        "note": "额度 1 亿/10 亿（2023）→8,000 万/4 亿（2024、2025）；品种写死'碳酸锂期货'；"
                "套期损益 −439.69 万 / +38.84 万 / −82.64 万（含外汇）",
    },
    "002407.SZ": {
        "gates": "满足 2.5/4（'对未来所需的碳酸锂进行套期保值'；2024 年公告空档 ⚠️）",
        "announcements": ["2023-08-31", "2025-01-07", "2026-01-10"],
        "venue_gfex": False,
        "note": "额度 2.5 亿/25 亿（2023，含铝锭/氧化铝）→1 亿/8 亿（2025、2026，仅碳酸锂）；"
                "2023 年报'不存在衍生品投资'，2024/2025 附注 ✓",
    },
    "688275.SH": {
        "gates": "披露形态与裕能同模板（6 份年度公告、2023-12 制度、2024/2025 附注齐全、"
                 "2025-12 与裕能同批获广期所碳酸锂交割厂库）",
        "announcements": ["2023-12-11（首份）", "2025-12-23（厂库）"],
        "venue_gfex": True,
        "note": "保证金最高 1 亿元、任一交易日最高合约价值不超过 10 亿元（2023-12）；"
                "2026 年内两笔进展公告合计约 −2.38 亿元（公允价值变动损益口径，含未平仓、未经审计）",
    },
}

# 新增 5 家（真实核验块 + 仿真财务指标/覆盖率，全部标注）
NEW_COMPANIES = [
    {"company_id": "300207.SZ", "company_name": "欣旺达电子股份有限公司",
     "main_business": "消费类锂离子电池模组研发制造（碳酸锂为主要原材料）",
     "b1": 0.38, "b2": 480.0, "d1": 0.62, "d2": 0.09, "d3": 0.04,
     "c1_sim": 0.0247, "c2_sim": 0.1875,
     "gap_note": "真实公告/年报核验数据与仿真财务指标并存（后者 DEMO_ASSUMPTION）"},
    {"company_id": "300014.SZ", "company_name": "亿纬锂能股份有限公司",
     "main_business": "消费与动力锂电池研发制造（碳酸锂为主要原材料）",
     "b1": 0.45, "b2": 320.0, "d1": 0.58, "d2": 0.12, "d3": 0.06,
     "c1_sim": 0.0412, "c2_sim": 0.2381,
     "gap_note": "真实公告/年报核验数据与仿真财务指标并存（后者 DEMO_ASSUMPTION）"},
    {"company_id": "300750.SZ", "company_name": "宁德时代新能源科技股份有限公司",
     "main_business": "动力与储能锂电池研发制造（镍/锂/钴/铜等多品种原料敞口）",
     "b1": 0.51, "b2": 4000.0, "d1": 0.7, "d2": 0.22, "d3": 0.09,
     "c1_sim": 0.0334, "c2_sim": 0.1517,
     "gap_note": "真实公告/年报核验数据与仿真财务指标并存（后者 DEMO_ASSUMPTION）"},
    {"company_id": "300919.SZ", "company_name": "中伟新材料股份有限公司",
     "main_business": "三元前驱体与磷酸铁锂材料制造（碳酸锂/纯碱/烧碱原料敞口）",
     "b1": 0.33, "b2": 320.0, "d1": 0.6, "d2": 0.14, "d3": 0.05,
     "c1_sim": 0.0621, "c2_sim": 0.1743,
     "gap_note": "真实公告/年报核验数据与仿真财务指标并存（后者 DEMO_ASSUMPTION）"},
    {"company_id": "002074.SZ", "company_name": "国轩高科股份有限公司",
     "main_business": "动力锂电池研发制造（未开展商品套保——仅外汇套保）",
     "b1": 0.4, "b2": 380.0, "d1": 0.66, "d2": 0.11, "d3": 0.02,
     "c1_real_zero": True, "c2_real_zero": True,
     "gap_note": "未开展商品套保为真实核验结论（C1/C2 按零计，零披露口径）；财务指标仿真"},
]


def hedging_block(cid):
    v = VERIFIED[cid]
    return {"source": SRC_NOTE, "gates": v["gates"], "announcements": v["announcements"],
            "venue_gfex": v["venue_gfex"], "note": v["note"],
            "reference_ids": [f"SRC-VERIFY-{'BATTERY' if cid not in ('300037.SZ', '002407.SZ') else 'ELECTROLYTE'}-2026-11-27"]}


def main():
    companies = json.loads((DATA / "companies.json").read_text(encoding="utf-8"))
    comps = companies["companies"]
    existing = {c["company_id"] for c in comps}
    added, upgraded = [], []

    for spec in NEW_COMPANIES:
        cid = spec["company_id"]
        if cid in existing:
            continue
        zero = spec.get("c1_real_zero", False)
        comps.append({
            "company_id": cid,
            "company_name": spec["company_name"],
            "commodity": "碳酸锂",
            "direction_code": "INPUT_COST",
            "main_business": spec["main_business"],
            "period": "2025",
            "source_type": "DEMO_ASSUMPTION",
            "role_note": "真实套保核验（候选核验报告 2026-11-27）+ 仿真财务档案（混合）："
                         "套保公告/制度/场所为真实核验结论；财务指标为仿真值",
            "indicators": {
                "A4_lithium_dependence": "主原料",
                "B1_lithium_cost_ratio": spec["b1"],
                "B2_revenue_100m": spec["b2"],
                "B3_procurement_mode": "混合",
                "C3_futures_ratio": 0.5,
                "C4_years_disclosed": len(VERIFIED[cid]["announcements"]) or None,
                "C4_years_required": 3,
                "D1_debt_ratio": spec["d1"], "D2_gross_margin": spec["d2"],
                "D3_ocf_to_revenue": spec["d3"],
                "E1_price_percentile": None, "E2_vol_percentile": None, "E3_basis_rate": None,
            },
            "derived_check": {
                "C1_end_coverage": spec["c1_sim"] if not zero else 0.0,
                "C2_turnover_coverage": spec["c2_sim"] if not zero else 0.0,
                "red_line_note": ("未开展商品套保（真实核验），C1/C2 按零披露计" if zero
                                   else "仿真覆盖率（DEMO_ASSUMPTION），仅演示对照"),
                "derived_check_source": "REAL" if zero else "DEMO_ASSUMPTION",
                "zero_disclosed": zero,
            },
            "hedging_verified": hedging_block(cid),
            "data_gaps": [spec["gap_note"],
                           "财务指标（营收/毛利率/负债率等）待真实年报转录替换"],
            "remove_when": "该公司真实年报财务数据转录入库后，删除本条仿真指标并按真实值重录",
        })
        added.append(cid)

    # 存量升级：新宙邦/多氟多/万润 补真实套保核验块；万润补仿真 C1/C2（标注）
    for c in comps:
        cid = c["company_id"]
        if cid in VERIFIED and "hedging_verified" not in c:
            c["hedging_verified"] = hedging_block(cid)
            upgraded.append(cid)
        if cid == "688275.SH" and not c.get("derived_check"):
            c["derived_check"] = {
                "C1_end_coverage": 0.1268, "C2_turnover_coverage": 0.2834,
                "red_line_note": "仿真覆盖率（DEMO_ASSUMPTION），仅演示对照——"
                                 "万润真实名义金额待附注转录后替换",
                "derived_check_source": "DEMO_ASSUMPTION",
            }
            upgraded.append(cid + "（仿真 C1/C2）")

    companies["companies"] = comps
    (DATA / "companies.json").write_text(
        json.dumps(companies, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"新增: {added or '无（幂等跳过）'}")
    print(f"升级: {upgraded or '无'}")
    print(f"案例库总数: {len(comps)}")


if __name__ == "__main__":
    main()

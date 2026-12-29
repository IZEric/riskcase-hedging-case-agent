# -*- coding: utf-8 -*-
"""生成仿真数据任务：组装 CaseAnalysisBundle + 市场参考数据 + 输入快照哈希。
数据边界：REAL 字段全部来自 _wind_raw/ 下 WIND 原始返回；DEMO_ASSUMPTION 字段
只取本脚本内写死的仿真假设，并登记进 simulation_register。
"""
import csv
import hashlib
import json
import math
import os

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "_wind_raw")
OUT = BASE


def load(name):
    with open(os.path.join(RAW, name), encoding="utf-8") as f:
        return json.load(f)


# ---------- 1. 市场序列（REAL） ----------
edb = load("edb_spot_series.json")
m = edb["metrics"][0]
spot = {dt: float(v) for dt, v in zip(m["date"], m["value"])}

fut, fut_settle = {}, {}
for y in (2023, 2024, 2025, 2026):
    fd = load(f"fut_{y}.json")
    for dt, v in zip(fd["dates"], fd["series"]["收盘价(元)"]):
        fut[dt] = float(v)
    for dt, v in zip(fd["dates"], fd["series"]["结算价(元)"]):
        fut_settle[dt] = float(v)

dates = sorted(set(spot) & set(fut))

csv_path = os.path.join(
    OUT, "市场参考数据_AU9999-SGE与SHFE-AU_2023-01-03至2026-12-18.csv")
with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["date", "spot_au9999_cny_per_g",
                "shfe_au_main_close_cny_per_g", "shfe_au_main_settle",
                "basis_rate_spot_minus_fut_over_spot",
                "source_spot", "source_fut"])
    for dt in dates:
        b = (spot[dt] - fut[dt]) / spot[dt]
        w.writerow([dt, f"{spot[dt]:.2f}", f"{fut[dt]:.2f}",
                    f"{fut_settle[dt]:.2f}", f"{b:.6f}",
                    "EDB:S0035819", "AU.SHF"])

# ---------- 2. 市场统计（REAL，窗口 2023-01-03 ~ 2026-12-18） ----------
svals = [spot[d] for d in sorted(spot)]
fdates = sorted(fut)
fvals = [fut[d] for d in fdates]
last = dates[-1]
spot_now, fut_now = spot[last], fut[last]

svals_sorted = sorted(svals)
e1_spot = sum(1 for v in svals_sorted if v <= spot_now) / len(svals_sorted)
fv_sorted = sorted(fvals)
e1_fut = sum(1 for v in fv_sorted if v <= fut_now) / len(fv_sorted)

rets = [math.log(svals[i] / svals[i - 1]) for i in range(1, len(svals))]
rvs = []
for i in range(20, len(rets) + 1):
    wk = rets[i - 20:i]
    mu = sum(wk) / len(wk)
    var = sum((r - mu) ** 2 for r in wk) / (len(wk) - 1)
    rvs.append(math.sqrt(var) * math.sqrt(252))
rv_now = rvs[-1]
rv_sorted = sorted(rvs)
e2 = sum(1 for v in rv_sorted if v <= rv_now) / len(rv_sorted)

basis_now = (spot_now - fut_now) / spot_now
b_all = [(spot[d] - fut[d]) / spot[d] for d in dates]
peak = max(svals)
peak_dt = sorted(spot)[svals.index(peak)]
ytd_ref = spot.get("20251231")
annual_avg = {}
for y in (2023, 2024, 2025, 2026):
    dy = [spot[d] for d in sorted(spot) if d.startswith(str(y))]
    annual_avg[y] = round(sum(dy) / len(dy), 2)

# ---------- 3. 财务派生（REAL 底数） ----------
REV25, GP25 = 273.03184, 102.7373          # 2025年报（WIND 财务 + AR 文本）
COGS25 = round(REV25 - GP25, 4)            # 170.2945
REV_H1, GM_H1 = 198.08373, 0.412641        # H1FY2026（WIND）
COGS_H1 = round(REV_H1 * (1 - GM_H1), 4)
INV_END25 = 160.4445                        # 2025年报：存货 16,044.45 百万

# ---------- 4. 仿真假设（DEMO_ASSUMPTION，登记入册） ----------
SIM_GOLD_RATIO = 0.80      # 黄金原材料成本/营业成本
SIM_PROC_MODE = "混合"
SIM_NOTIONAL_END = 4.50    # 亿元，2026 试点期末名义
SIM_NOTIONAL_BUY = 12.00   # 亿元，2026 试点期内购入名义
SIM_FUT_RATIO = 0.65
SIM_YEARS_DISCLOSED = 1

gold_cost = round(COGS25 * SIM_GOLD_RATIO, 2)
inv_grams = round(INV_END25 * 1e8 / annual_avg[2025], 0)      # 克
buy_grams = round(gold_cost * 1e8 / annual_avg[2025], 0)      # 克
pilot_lots = round(SIM_NOTIONAL_END * 1e8 / fut_now / 1000, 0)  # 手
c1 = round(SIM_NOTIONAL_END / COGS25, 4)
c2 = round(SIM_NOTIONAL_BUY / COGS25, 4)
c4 = round(SIM_YEARS_DISCLOSED / 3, 4)

# ---------- 5. 输入快照与哈希 ----------
snapshot_files = sorted(os.listdir(RAW))
snapshot = {"generated_at": "2026-12-20",
            "note": "CaseAnalysisBundle CASE-AU-DEMO-001 的输入快照：WIND 原始返回文件清单与哈希",
            "files": []}
for fn in snapshot_files:
    with open(os.path.join(RAW, fn), "rb") as f:
        h = hashlib.sha256(f.read()).hexdigest()
    snapshot["files"].append({"file": "_wind_raw/" + fn, "sha256": h})
snap_path = os.path.join(OUT, "input_snapshot_CASE-AU-DEMO-001.json")
with open(snap_path, "w", encoding="utf-8") as f:
    json.dump(snapshot, f, ensure_ascii=False, indent=1)
with open(snap_path, "rb") as f:
    INPUT_HASH = hashlib.sha256(f.read()).hexdigest()

# ---------- 6. Provenance 工具 ----------
def prov(source_type, ref, method, status="CHECKED", version="1.0"):
    return {"source_type": source_type, "verification_method": method,
            "verification_status": status, "reference_id": ref, "version": version}

def field(value, unit, field_status, provenance):
    return {"value": value, "unit": unit, "provenance": provenance,
            "field_status": field_status}

P_AR = "SRC-AU-AR2025"
P_ANN = "SRC-AU-HKANN-2026"
P_FIN = "SRC-AU-FINWIND-2026"
P_SGE = "SRC-AU-SGE-2026"
P_SHFE = "SRC-AU-SHFE-2026"
P_SIM = "SRC-SIM-AU-001"
P_FRAME = "SRC-FRAME-C1C2C4"
P_CTF = "SRC-01929-CHECK-2026"

fin_real = ("WIND stock_get_company_finance_analysis 6181.HK 合并报表结构化数据，"
            "与 2025 年度报告披露值交叉核对一致")
sim_method_tpl = ("仿真生成（见 simulation_register {sid}）：{rule}；"
                  "数值落在行业常态带内，仅供系统演示，不得作为真实结论引用")

# ---------- 7. Bundle ----------
bundle = {
    "kind": "CaseAnalysisBundle",
    "schema_version": "1.0",
    "bundle_id": "CASE-AU-DEMO-001",
    "task_id": "SYN_AU_TASK_001",
    "company_id": "SYN_GOLD_DEMO_001",
    "generation_id": "SYN_AU_GEN_001",
    "input_version": 1,
    "input_hash": INPUT_HASH,
    "producer_node": "riskcase",
    "as_of": "2026-12-18",
    "reference_ids": [P_SGE, P_SHFE, P_AR, P_ANN, P_FIN,
                      "SRC-002574-HEDGE-2026", "SRC-002345-HEDGE-2026",
                      "SRC-600612-IR-2026", "SRC-POLICY-GOLD-TAX-2026",
                      P_CTF, P_SIM, P_FRAME],
    "outcome": "SUCCESS",
    "identity_status": "CONFIRMED",
    "company_name": "老铺黄金股份有限公司",

    "profile": {
        "revenue_100m": field(REV25, "亿元", "PUBLIC_CORROBORATED",
                              prov("PUBLIC_SOURCE", P_AR, fin_real)),
        "cost_total_100m": field(COGS25, "亿元", "PUBLIC_CORROBORATED",
                                 prov("PUBLIC_SOURCE", P_AR,
                                      "营业总收入减毛利额复算（273.0318-102.7373），"
                                      "两底数均为 2025 年度报告披露值")),
        "commodity_cost_ratio": field(SIM_GOLD_RATIO, "ratio", "USER_PROVIDED_UNCORROBORATED",
                                      prov("DEMO_ASSUMPTION", P_SIM,
                                           sim_method_tpl.format(sid="SIM-AU-001",
                                                                 rule="黄金原材料占营业成本 0.80（参考黄金珠宝行业 0.70-0.90 常态带取中上沿）",
                                                                 ))),
        "procurement_mode": field(SIM_PROC_MODE, None, "USER_PROVIDED_UNCORROBORATED",
                                  prov("DEMO_ASSUMPTION", P_SIM,
                                       sim_method_tpl.format(sid="SIM-AU-002",
                                                             rule="供应商高度集中（前五大 91.4%、最大 55.3% 为真实披露）但合同期限结构未披露，"
                                                                  "按三分法取中间档'混合'")),
                                       ),
        "commodity_dependence": field("主原料", None, "PUBLIC_CORROBORATED",
                                      prov("PUBLIC_SOURCE", P_AR,
                                           "存货主要为原材料/半成品/制成品，黄金为产品主体材料；"
                                           "配售公告明确'黄金原材料价格走高导致采购成本增加'")),
        "debt_ratio": field(0.477937, "ratio", "PUBLIC_CORROBORATED",
                            prov("PUBLIC_SOURCE", P_FIN, "FY2025 资产负债率 47.7937%（WIND 关键比率）")),
        "gross_margin": field(0.376283, "ratio", "PUBLIC_CORROBORATED",
                              prov("PUBLIC_SOURCE", P_AR, "FY2025 销售毛利率 37.6283%（WIND），与年报毛利额/营收复算一致")),
        "ocf_to_revenue": field(-0.250816, "ratio", "PUBLIC_CORROBORATED",
                                prov("PUBLIC_SOURCE", P_FIN,
                                     "FY2025 经营现金净流量 -68.4820 亿 / 营收 273.0318 亿；H1FY2026 单期已转正（+20.0824 亿，占营收 10.14%）")),
        "notional_end_100m": field(SIM_NOTIONAL_END, "亿元", "USER_PROVIDED_UNCORROBORATED",
                                   prov("DEMO_ASSUMPTION", P_SIM,
                                        sim_method_tpl.format(sid="SIM-AU-003",
                                                              rule="假设 2026 年试运行小规模套保：期末名义 4.50 亿元（SHFE 沪金卖出期货+银行黄金租赁/远期组合），"
                                                                   "约为营业成本 2.64%（C1 红线 1%-150% 内）"))),
        "notional_purchased_100m": field(SIM_NOTIONAL_BUY, "亿元", "USER_PROVIDED_UNCORROBORATED",
                                         prov("DEMO_ASSUMPTION", P_SIM,
                                              sim_method_tpl.format(sid="SIM-AU-004",
                                                                    rule="假设期内购入名义 12.00 亿元（循环滚动），约为营业成本 7.05%（C2 红线 2%-300% 内）"))),
        "futures_ratio": field(SIM_FUT_RATIO, "ratio", "USER_PROVIDED_UNCORROBORATED",
                               prov("DEMO_ASSUMPTION", P_SIM,
                                    sim_method_tpl.format(sid="SIM-AU-005",
                                                          rule="期货（含上金所延期）名义占全部衍生品名义 0.65，其余为银行黄金租赁/远期"))),
        "hedge_years_disclosed": field(SIM_YEARS_DISCLOSED, "年", "USER_PROVIDED_UNCORROBORATED",
                                       prov("DEMO_ASSUMPTION", P_SIM,
                                            sim_method_tpl.format(sid="SIM-AU-006",
                                                                  rule="真实检索结论：2023-2025 未检索到任何套保披露；仿真假设 2026 年首次试点并披露 1 年，"
                                                                       "与'无历史披露'的检索结论相容"))),
        "hedge_years_required": field(3, "年", "PUBLIC_CORROBORATED",
                                      prov("PUBLIC_SOURCE", P_FRAME,
                                           "项目框架定义：2023 年以来应披露年数（2023/2024/2025 三年）")),
        "direction": field("INPUT_COST", None, "PUBLIC_CORROBORATED",
                           prov("PUBLIC_SOURCE", P_ANN,
                                "净采购方：黄金原材料采购成本随金价上行（2025-05-08 配售公告原文）")),
        "commodity": field("黄金", None, "PUBLIC_CORROBORATED",
                           prov("PUBLIC_SOURCE", P_AR, "主营高端古法黄金珠宝，黄金为主要原材料")),
    },

    "risk_paths": [
        {
            "risk_path_id": "RP-AU-INV-001",
            "commodity": "黄金",
            "direction_code": "OUTPUT_REVENUE",
            "business_link": {
                "support_type": "DIRECT_SOURCE",
                "company_id": "SYN_GOLD_DEMO_001",
                "period": "FY2025",
                "reference_ids": [P_AR, P_ANN],
                "unknown_conditions": [],
                "allowed_wording": "公司主营高端古法黄金珠宝零售，产品以黄金为主要原材料，"
                                   "期末存货以原材料、半成品、制成品为主。",
            },
            "exposure_direction": {
                "support_type": "DIRECT_SOURCE",
                "company_id": "SYN_GOLD_DEMO_001",
                "period": "2026-12-18",
                "reference_ids": [P_AR, P_SGE],
                "unknown_conditions": ["存货按 2026 年中报口径的最新余额未披露"],
                "allowed_wording": "公司持有大额黄金类存货，金价下跌时存货可变现净值与按克计价售价承压；"
                                   "2026 年上金所 Au99.99 自 1 月高点回落约三成半。",
            },
            "transmission": {
                "support_type": "DIRECT_SOURCE",
                "company_id": "SYN_GOLD_DEMO_001",
                "period": "2023-01-03/2026-12-18",
                "reference_ids": [P_SGE, P_SHFE, P_AR],
                "unknown_conditions": ["存货成本基础（分年买入价层）未披露，单克毛利传导幅度无法定量"],
                "allowed_wording": "公司定价以上金所金价为锚（年报引用上金所月度市场报告），"
                                   "金价下行沿'金价下跌→存货可变现净值与新品售价下移→单位毛利压缩'传导。",
            },
            "business_impact": {
                "support_type": "CONDITIONAL_INFERENCE",
                "company_id": "SYN_GOLD_DEMO_001",
                "period": "2026",
                "reference_ids": [],
                "inference_conditions": [
                    "存货余额维持年报量级（160.44 亿元，2025-12-31）",
                    "存货成本基础高于当前金价对应水平",
                    "未检索到公司已开展商品套期保值的公开披露",
                ],
                "unknown_conditions": [
                    "存货实际成本与可变现净值缺口",
                    "品牌溢价对金价下跌的吸收能力",
                ],
                "allowed_wording": "若金价延续回落且存货成本基础偏高，则公司存货存在减值计提压力，"
                                   "按克计价产品的单位毛利可能收窄；公司高毛利率（FY2025 37.63%）"
                                   "在短期内提供缓冲，但缓冲幅度无法定量。",
            },
        },
        {
            "risk_path_id": "RP-AU-INPUT-001",
            "commodity": "黄金",
            "direction_code": "INPUT_COST",
            "business_link": {
                "support_type": "DIRECT_SOURCE",
                "company_id": "SYN_GOLD_DEMO_001",
                "period": "FY2025",
                "reference_ids": [P_AR, P_ANN],
                "unknown_conditions": [],
                "allowed_wording": "公司持续采购黄金原材料用于生产备货，供应商须为上金所会员单位。",
            },
            "exposure_direction": {
                "support_type": "DIRECT_SOURCE",
                "company_id": "SYN_GOLD_DEMO_001",
                "period": "FY2024/FY2025",
                "reference_ids": [P_ANN],
                "unknown_conditions": [],
                "allowed_wording": "黄金原材料价格上行直接推高采购成本（2025-05-08 配售公告："
                                   "'黄金原材料的价格仍在持续走高，也导致采购黄金的成本继续增加'）。",
            },
            "transmission": {
                "support_type": "DIRECT_SOURCE",
                "company_id": "SYN_GOLD_DEMO_001",
                "period": "FY2025",
                "reference_ids": [P_AR, P_SGE],
                "unknown_conditions": ["黄金原材料成本占营业成本比例未披露（本包为仿真假设 0.80）"],
                "allowed_wording": "采购锚定上金所金价，金价上行沿'金价上涨→原材料采购成本上升'传导；"
                                   "公司毛利率 37% 以上，成本转嫁能力显著强于低毛利同业。",
            },
            "business_impact": {
                "support_type": "CONDITIONAL_INFERENCE",
                "company_id": "SYN_GOLD_DEMO_001",
                "period": "FY2026",
                "reference_ids": [],
                "inference_conditions": [
                    "黄金原材料占营业成本比例取仿真假设 0.80",
                    "采购节奏维持 FY2025 量级（复算约 17.1 吨/年）",
                ],
                "unknown_conditions": ["实际采购量与合同定价结构"],
                "allowed_wording": "若金价大幅上行且售价联动滞后，则年化采购成本每上涨 10% 约"
                                   "增加 13.6 亿元支出（按仿真成本占比 0.80 与 FY2025 营业成本测算）；"
                                   "该测算为条件性推算，不代表公司实际敞口。",
            },
        },
    ],

    "fact_cards": [
        {
            "fact_card_id": "FC-AU-01",
            "company_id": "SYN_GOLD_DEMO_001",
            "scope": "主营与商品关联",
            "period": "FY2025",
            "risk_direction": "INPUT_COST",
            "evidence_ids": [P_AR, P_ANN],
            "license_status": "PUBLIC_REACHABLE",
            "version": "1.0",
            "text_without_raw_numbers": "老铺黄金股份有限公司是经中国黄金协会认证的古法黄金品牌，"
                                        "主营高端古法黄金珠宝的研产供销，产品以黄金为主要原材料，"
                                        "于香港联交所主板上市（股份代号 6181）。",
            "typed_placeholders": ["STOCK_CODE", "REVENUE_FY2025_100M"],
        },
        {
            "fact_card_id": "FC-AU-02",
            "company_id": "SYN_GOLD_DEMO_001",
            "scope": "采购端结构与集中度",
            "period": "FY2025",
            "risk_direction": "INPUT_COST",
            "evidence_ids": [P_AR],
            "license_status": "PUBLIC_REACHABLE",
            "version": "1.0",
            "text_without_raw_numbers": "公司要求境内黄金原料供应商具备上海黄金交易所会员资格；"
                                        "报告期最大供应商北京工美集团有限责任公司为中国合资格黄金供应商"
                                        "及上金所综合会员，前五大供应商采购额占采购总额比例超过九成，"
                                        "最大供应商占比过半。",
            "typed_placeholders": ["TOP5_SUPPLIER_PCT", "TOP1_SUPPLIER_PCT"],
        },
        {
            "fact_card_id": "FC-AU-03",
            "company_id": "SYN_GOLD_DEMO_001",
            "scope": "存货规模与周转",
            "period": "FY2024/FY2025",
            "risk_direction": "OUTPUT_REVENUE",
            "evidence_ids": [P_AR],
            "license_status": "PUBLIC_REACHABLE",
            "version": "1.0",
            "text_without_raw_numbers": "公司存货由 2024 年末约四十一亿元增至 2025 年末约一百六十亿元，"
                                        "主要系应对春节旺季的产品增量需求；存货周转天数由 2024 年度 195 天"
                                        "升至 2025 年度 216 天。",
            "typed_placeholders": ["INVENTORY_END2024_100M", "INVENTORY_END2025_100M",
                                   "INVENTORY_TURNOVER_DAYS_2024", "INVENTORY_TURNOVER_DAYS_2025"],
        },
        {
            "fact_card_id": "FC-AU-04",
            "company_id": "SYN_GOLD_DEMO_001",
            "scope": "套期保值与衍生品现状（负面检索结论）",
            "period": "FY2025",
            "risk_direction": "BOTH",
            "evidence_ids": [P_AR, P_ANN],
            "license_status": "PUBLIC_REACHABLE",
            "version": "1.0",
            "text_without_raw_numbers": "截至 2025 年度报告，公司披露并无外币对冲政策；公开渠道"
                                        "（年报检索文本与港交所公告检索）未检索到公司开展商品套期保值、"
                                        "期货、期权、远期或黄金租赁业务的披露。该结论限于检索范围，"
                                        "不等于绝对不存在。",
            "typed_placeholders": [],
        },
        {
            "fact_card_id": "FC-AU-05",
            "company_id": "SYN_GOLD_DEMO_001",
            "scope": "财务韧性",
            "period": "FY2025/H1FY2026",
            "risk_direction": "BOTH",
            "evidence_ids": [P_FIN, P_AR],
            "license_status": "PUBLIC_REACHABLE",
            "version": "1.0",
            "text_without_raw_numbers": "公司盈利能力与杠杆水平显著优于黄金珠宝同业：毛利率约四成、"
                                        "资产负债率约五成以下、ROE 高位；FY2025 经营现金流为负，"
                                        "H1FY2026 单期转正，存货占用高企是现金流的主要拖累。",
            "typed_placeholders": ["GROSS_MARGIN_FY2025", "DEBT_RATIO_FY2025",
                                   "OCF_FY2025_100M", "OCF_H1FY2026_100M"],
        },
        {
            "fact_card_id": "FC-AU-06",
            "company_id": "SYN_GOLD_DEMO_001",
            "scope": "市场状态（行情实算）",
            "period": "2023-01-03/2026-12-18",
            "risk_direction": "BOTH",
            "evidence_ids": [P_SGE, P_SHFE],
            "license_status": "PUBLIC_REACHABLE",
            "version": "1.0",
            "text_without_raw_numbers": "上金所 Au99.99 现货自 2023 年初不足每克四百二十元持续上行，"
                                        "于 2026 年 1 月末创每克一千二百四十元以上高点后回落，"
                                        "现价处于近四年约六成八分位；二十日已实现波动率处于高分位；"
                                        "现货对沪金主力基差率在小幅贴水区间。",
            "typed_placeholders": ["PRICE_PERCENTILE", "VOL_PERCENTILE", "BASIS_RATE"],
        },
    ],

    "case_records": [
        {
            "case_record_id": "CR-002574-FY2025-01",
            "reference_status": "REFERENCEABLE",
            "reference_note": "反面警示型可比：套保公告与年报财务均为可回溯的真实披露",
            "company_id": "SYN_GOLD_DEMO_001",
            "commodity": "黄金",
            "occurred_period": "FY2025（年报于 2026-04-26 披露）",
            "reference_ids": ["SRC-002574-HEDGE-2026"],
            "summary": "明牌珠宝（002574.SZ）为黄金珠宝企业，自 2020 年起每年披露套期保值公告，"
                       "通过卖出上金所 AU(T+D)、向银行租入黄金、期货卖空对冲发出黄金产品"
                       "可变现净值低于库存成本的风险；FY2025 公司营收同比下滑，净利转亏，"
                       "销售毛利率降至个位数低段。其套保结构以'防跌'为主，未对'涨价挤压低毛利'形成对冲。",
            "transfer_boundary": "教训型迁移：低毛利黄金珠宝企业在金价单边上行期的成本挤压与"
                                 "下行期的库存减值风险，对老铺黄金'存货高位+金价回落'情景有警示意义；"
                                 "但明牌毛利率与经营模式（低毛利、代销占比高）与老铺高端自营差异大，"
                                 "其亏损幅度不可线性外推至老铺黄金；其'防跌'套保工具组合（AU(T+D)/租赁/期货卖空）"
                                 "可迁移，'低覆盖'做法不可复制。",
        },
        {
            "case_record_id": "CR-002345-2023TO2026-01",
            "reference_status": "REFERENCEABLE",
            "reference_note": "正面参考型可比：四年连续套保公告原文可回溯",
            "company_id": "SYN_GOLD_DEMO_001",
            "commodity": "黄金",
            "occurred_period": "2023-04 至 2026-03（逐年披露）",
            "reference_ids": ["SRC-002345-HEDGE-2026"],
            "summary": "潮宏基（002345.SZ）连续四年（2023-2026）披露黄金存货套期保值公告，"
                       "工具限定为上金所黄金延期交收、期货公司黄金期货及黄金租赁，并以"
                       "'黄金远期交易与黄金租赁组合'锁定租赁敞口，远期交易额度不得超过实际"
                       "黄金租赁总量；FY2025 营收同比正增长，毛利率约两成二，经营现金流小幅为负。",
            "transfer_boundary": "正面参考：'存货全额覆盖意识+工具组合（延期/期货/租赁/远期）+"
                                 "额度与实际库存挂钩'的治理结构可迁移至老铺黄金情景；"
                                 "潮宏基毛利率与渠道结构（加盟为主）与老铺差异大，其覆盖率水平"
                                 "不可直接照搬；其 FY2025 增长受益于时尚黄金消费景气，非纯套保贡献。",
        },
        {
            "case_record_id": "CR-600612-2026Q3-01",
            "reference_status": "NOT_REFERENCEABLE",
            "reference_note": "证据为投资者关系活动记录的检索摘要（二手转述，无公告原文），"
                              "只作行业背景参考，不得作为报告直接引用的可比案例",
            "company_id": "SYN_GOLD_DEMO_001",
            "commodity": "黄金",
            "occurred_period": "2026-11-13 披露（涉及 2026 年前三季度）",
            "reference_ids": ["SRC-600612-IR-2026"],
            "summary": "老凤祥（600612.SH）在投资者关系活动中说明，利用上海黄金交易所交易工具、"
                       "商业银行黄金租赁等业务对冲原材料价格波动，相关会计影响体现在公允价值变动损益；"
                       "2026 年前三季度经营现金流为负且同比大幅下降，三季度金融资产公允价值变动损益为负。"
                       "FY2025 公司营收同比小幅下滑，毛利率保持低个位数，经营现金流大额为正。",
            "transfer_boundary": "行业背景参考：头部黄金珠宝企业已将'上金所工具+银行黄金租赁'纳入常态"
                                 "对冲安排，可作为老铺黄金当前'无披露套保'状态的行业对照；"
                                 "老凤祥为批发/加盟为主、毛利率低个位数，套保的会计表现（公允价值变动损益扰动）"
                                 "对老铺的启示是工具选择需匹配高毛利自营模式的报表结构，套保规模不可照搬。",
        },
    ],

    "scenario_candidates": [
        {
            "scenario_id": "SCN-CAND-AU-01",
            "commodity": "黄金",
            "risk_path_id": "RP-AU-INV-001",
            "as_of": "2026-12-18",
            "description": "若金价延续 2026 年回落趋势（自 1 月高点已回落约三成半，二十日波动率"
                           "仍处高分位），则期末黄金类存货的可变现净值与按克计价售价进一步承压，"
                           "可能出现存货减值计提与单位毛利收窄。",
            "source_ref_ids": [P_SGE, P_SHFE, P_AR],
            "status": "INPUTS_INCOMPLETE",
            "missing_inputs": [
                "存货成本基础的分年价格层（年报检索文本未含存货附注明细）",
                "2026 年中报口径存货余额",
                "套保覆盖率（当前仅有仿真试点口径 SIM-AU-003/004）",
                "存货可变现净值测试参数（估计售价-销售费用结构）",
            ],
        },
        {
            "scenario_id": "SCN-CAND-AU-02",
            "commodity": "黄金",
            "risk_path_id": "RP-AU-INPUT-001",
            "as_of": "2026-12-18",
            "description": "若金价反弹向 2026 年 1 月高点区域回升，则黄金原材料采购成本重新上行，"
                           "采购端敞口扩大；同时按克计价存货增值、售价端受益，两端净影响取决于"
                           "补库节奏与售价联动滞后。",
            "source_ref_ids": [P_SGE, P_SHFE, P_ANN],
            "status": "INPUTS_INCOMPLETE",
            "missing_inputs": [
                "月度采购量与合同定价结构（长协/散单占比未披露）",
                "黄金原材料成本占比（本包为仿真假设 0.80）",
                "售价联动机制与滞后周期",
            ],
        },
    ],

    "data_gaps": [
        "套期保值与衍生品持有明细、名义金额：WIND 公告与年报检索均未发现老铺黄金商品套保披露，"
        "profile 中 notional_*、futures_ratio、hedge_years_disclosed 为仿真试点假设（SIM-AU-003/004/005/006），"
        "不得作为真实结论引用。",
        "黄金原材料成本占营业成本比例：公司未披露，profile.commodity_cost_ratio 为仿真假设（SIM-AU-001，行业常态带内取值）。",
        "采购合同期限结构（长协/散单占比）：未披露，profile.procurement_mode 为仿真假设（SIM-AU-002），"
        "供应商集中度（前五大 91.4%、最大 55.3%）为真实披露。",
        "存货成本基础分年价格层与 2026 年中报存货余额：年报检索文本未含存货附注明细，"
        "存货 NRV 情景只能定性（SCN-CAND-AU-01 状态 INPUTS_INCOMPLETE）。",
        "hedge_years_required=3 沿用项目框架按 A 股披露节奏定义；老铺黄金为港股主体，"
        "港交所对衍生品披露的要求与 A 股不同，该门槛对港股主体的适用性待业务确认。",
        "周大福（1929.HK）等同业港股主体的年报衍生品附注未纳入本次对比（WIND 公告检索未返回其"
        "套保结构原文），第四步对比仅覆盖 A 股三家真实样本。",
    ],

    # ---------- 扩展块（Request.md 实例与基座修订提案 B 允许的扩展） ----------
    "simulation_register": [
        {"sim_id": "SIM-AU-001", "field": "profile.commodity_cost_ratio",
         "value": SIM_GOLD_RATIO, "unit": "ratio",
         "rule": "黄金原材料成本/营业成本，参考黄金珠宝行业 0.70-0.90 常态带取 0.80",
         "bound_check": "落在常态带内", "real_anchor": "营业成本 170.2945 亿为真实复算值"},
        {"sim_id": "SIM-AU-002", "field": "profile.procurement_mode",
         "value": SIM_PROC_MODE, "unit": None,
         "rule": "三分法（长协为主/混合/散单为主）取'混合'：供应商集中度为真实披露，"
                 "但合同期限结构未披露，不取极端档",
         "bound_check": "取中间档，避免偏常值", "real_anchor": "前五大供应商 91.4%、最大 55.3%（真实）"},
        {"sim_id": "SIM-AU-003", "field": "profile.notional_end_100m",
         "value": SIM_NOTIONAL_END, "unit": "亿元",
         "rule": "假设 2026 年小规模套保试点期末名义金额：约当 570 手沪金期货（1000 克/手），"
                 "折合约 5.7 吨黄金名义，对应 C1=2.64%",
         "bound_check": "C1 在 1%-150% 红线内；名义量级远小于 20.1 吨存货金当量，属试点而非全覆盖",
         "real_anchor": "分母营业成本 170.2945 亿、换算价 SHFE 主力收盘 794.08 元/克均为真实值"},
        {"sim_id": "SIM-AU-004", "field": "profile.notional_purchased_100m",
         "value": SIM_NOTIONAL_BUY, "unit": "亿元",
         "rule": "假设期内循环滚动购入名义 12 亿元，对应 C2=7.05%",
         "bound_check": "C2 在 2%-300% 红线内", "real_anchor": "同 SIM-AU-003"},
        {"sim_id": "SIM-AU-005", "field": "profile.futures_ratio",
         "value": SIM_FUT_RATIO, "unit": "ratio",
         "rule": "期货（含上金所延期）名义占全部衍生品名义 0.65，其余为银行租赁/远期",
         "bound_check": "介于 0-1，结构与同业公告的工具组合相容",
         "real_anchor": "同业工具结构（明牌/潮宏基公告）为真实参照"},
        {"sim_id": "SIM-AU-006", "field": "profile.hedge_years_disclosed",
         "value": SIM_YEARS_DISCLOSED, "unit": "年",
         "rule": "真实检索为 2023-2025 零披露；仿真假设 2026 年首次试点披露 1 年，"
                 "与检索结论相容且不虚构历史",
         "bound_check": "C4=0.3333（低于 1，如实反映无历史），不拔高连续性",
         "real_anchor": "'未检索到套保披露'为真实负面检索结论"},
        {"sim_id": "SIM-AU-007", "field": "risk_paths/RP-AU-INPUT-001.business_impact 与报告敞口测算",
         "value": {"annual_gold_cost_100m": gold_cost, "annual_buy_tonnes": round(buy_grams / 1e6, 2),
                   "inventory_gold_equivalent_tonnes": round(inv_grams / 1e6, 2),
                   "pilot_lots_shfe": pilot_lots},
         "unit": None,
         "rule": "黄金克当量换算：金额 ÷ 2025 年现货均价 797.75 元/克；期货手数按 SHFE 主力收盘 794.08 元/克、1000 克/手",
         "bound_check": "换算只用于演示，链条上每个输入的仿真属性单独登记",
         "real_anchor": "存货 160.4445 亿（年报）、现货均价与期货收盘（行情实算）为真实值"},
    ],

    "market_reference": {
        "window": {"start": "2023-01-03", "end": "2026-12-18",
                   "spot_observations": len(svals),
                   "common_trading_dates": len(dates),
                   "note": "E1/E2 在现货全序列（961 日）上实算；E3 与 CSV 只含现货行情齐备的"
                           "共同交易日（960 日）。与项目相似度框架'上市以来全历史'窗口口径对齐"},
        "E1_price_percentile": {"value": round(e1_spot, 4), "basis": "SGE Au9999 现货收盘",
                                "fut_value": round(e1_fut, 4), "field_status": "PUBLIC_CORROBORATED"},
        "E2_vol_percentile": {"value": round(e2, 4),
                              "realized_vol_20d_annualized": round(rv_now, 4),
                              "field_status": "PUBLIC_CORROBORATED"},
        "E3_basis_rate": {"value": round(basis_now, 6),
                          "mean": round(sum(b_all) / len(b_all), 6),
                          "min": round(min(b_all), 6), "max": round(max(b_all), 6),
                          "definition": "(现货-期货主力收盘)/现货，2026-12-18",
                          "field_status": "PUBLIC_CORROBORATED"},
        "spot_last": {"date": last, "value": spot_now, "unit": "元/克"},
        "fut_last": {"date": last, "value": fut_now, "unit": "元/克"},
        "spot_peak": {"date": peak_dt, "value": peak},
        "drawdown_from_peak": round(spot_now / peak - 1, 6),
        "ytd_2026": round(spot_now / ytd_ref - 1, 6),
        "annual_avg_spot": annual_avg,
        "provenance": prov("PUBLIC_SOURCE", P_SGE, "EDB S0035819 日频收盘价与 WIND AU.SHF 主力连续日线，"
                                                   "程序实算（build_deliverables.py 可复现）"),
    },

    "sources": [
        {"reference_id": P_SGE, "source_type": "PUBLIC_SOURCE",
         "title": "上海金交所:收盘价:黄金现货:Au9999（EDB 代码 S0035819，日频，2002-10-30 起）",
         "publisher": "上海黄金交易所（经 WIND EDB）", "retrieved_at": "2026-12-20",
         "wind_tool": "economic_get_indicator_series",
         "content_hash": hashlib.sha256(open(os.path.join(RAW, "edb_spot_series.json"), "rb").read()).hexdigest()},
        {"reference_id": P_SHFE, "source_type": "PUBLIC_SOURCE",
         "title": "SHFE黄金主力连续（AU.SHF）日行情 2022-12-30 至 2026-12-18",
         "publisher": "上海期货交易所（经 WIND）", "retrieved_at": "2026-12-20",
         "wind_tool": "securities_get_trend（fut_2023/2024/2025/2026.json）",
         "content_hash": hashlib.sha256(
             "".join(hashlib.sha256(open(os.path.join(RAW, f"fut_{y}.json"), "rb").read()).hexdigest()
                     for y in (2023, 2024, 2025, 2026)).encode()).hexdigest()},
        {"reference_id": P_AR, "source_type": "PUBLIC_SOURCE",
         "title": "老铺黄金《2025 年度报告》（2026-04-16 刊发；营收/毛利额/存货/供应商集中度/无外币对冲政策等摘录）",
         "publisher": "香港交易所披露易（经 WIND get_company_announcements）", "retrieved_at": "2026-12-20",
         "wind_tool": "get_company_announcements",
         "content_hash": hashlib.sha256(open(os.path.join(RAW, "laopu_ar_hedge.json"), "rb").read()).hexdigest()},
        {"reference_id": P_ANN, "source_type": "PUBLIC_SOURCE",
         "title": "老铺黄金港交所公告集：IPO（2024-06-28）、配售新H股（2025-05-08）、正面盈利预告"
                  "（2025-02-20 / 2026-07-27）、Q1 业绩说明会数据更新（2026-03-23）、EGM 通告（2026-11-09）",
         "publisher": "香港交易所披露易（经 WIND get_company_announcements）", "retrieved_at": "2026-12-20",
         "wind_tool": "get_company_announcements",
         "content_hash": hashlib.sha256(open(os.path.join(RAW, "laopu_announcements_hedge.json"), "rb").read()).hexdigest()},
        {"reference_id": P_FIN, "source_type": "PUBLIC_SOURCE",
         "title": "老铺黄金（6181.HK）FY2023-FY2025 年报及 H1FY2026 中报财务摘要（合并报表，人民币亿元）",
         "publisher": "WIND stock_get_company_finance_analysis", "retrieved_at": "2026-12-20",
         "wind_tool": "stock_get_company_finance_analysis",
         "content_hash": hashlib.sha256(
             hashlib.sha256(open(os.path.join(RAW, "laopu_finance_fy23_25.json"), "rb").read()).hexdigest().encode()
         ).hexdigest()},
        {"reference_id": "SRC-002574-HEDGE-2026", "source_type": "PUBLIC_SOURCE",
         "title": "明牌珠宝（002574.SZ）历年套期保值公告（2020/2022/2023/2024/2025/2026）及 FY2025 财务摘要",
         "publisher": "巨潮资讯（经 WIND）", "retrieved_at": "2026-12-20",
         "wind_tool": "get_company_announcements + stock_get_company_finance_analysis",
         "content_hash": hashlib.sha256(open(os.path.join(RAW, "mp_hedge_ann.json"), "rb").read()).hexdigest()},
        {"reference_id": "SRC-002345-HEDGE-2026", "source_type": "PUBLIC_SOURCE",
         "title": "潮宏基（002345.SZ）黄金存货套期保值公告（2023-2026）及黄金远期+租赁组合业务公告、FY2025 财务摘要",
         "publisher": "巨潮资讯（经 WIND）", "retrieved_at": "2026-12-20",
         "wind_tool": "get_company_announcements + stock_get_company_finance_analysis",
         "content_hash": hashlib.sha256(open(os.path.join(RAW, "chj_fy25.json"), "rb").read()).hexdigest()},
        {"reference_id": "SRC-600612-IR-2026", "source_type": "PUBLIC_SOURCE",
         "title": "老凤祥（600612.SH）投资者关系活动记录表（2026-11-13，三季报业绩说明会：上金所工具+黄金租赁对冲）及 FY2025 财务摘要",
         "publisher": "上交所（经 WIND）", "retrieved_at": "2026-12-20",
         "wind_tool": "get_company_announcements + stock_get_company_finance_analysis",
         "content_hash": hashlib.sha256(open(os.path.join(RAW, "lfx_fy25.json"), "rb").read()).hexdigest()},
        {"reference_id": "SRC-POLICY-GOLD-TAX-2026", "source_type": "PUBLIC_SOURCE",
         "title": "财政部 税务总局关于黄金有关税收政策的公告（2025 年第 11 号；投资属性/商品属性区分）"
                  "——经中国黄金 2026-01-31 设立分公司公告转述引用",
         "publisher": "财政部/税务总局（二手转述）", "retrieved_at": "2026-12-20",
         "wind_tool": "get_company_announcements",
         "content_hash": hashlib.sha256(open(os.path.join(RAW, "cnau_hedge_ann.json"), "rb").read()).hexdigest()},
        {"reference_id": P_CTF, "source_type": "PUBLIC_SOURCE",
         "title": "周大福（1929.HK）年报检索核对（2020-2026：检索仅返回物业租赁等表格，"
                  "未返回商品套保/衍生品结构原文）——用于 GAP-6 缺口核实，不进入 case_records",
         "publisher": "香港交易所披露易（经 WIND get_company_announcements）", "retrieved_at": "2026-12-20",
         "wind_tool": "get_company_announcements",
         "content_hash": hashlib.sha256(open(os.path.join(RAW, "ctf_hedge_ann.json"), "rb").read()).hexdigest()},
        {"reference_id": P_SIM, "source_type": "DEMO_ASSUMPTION",
         "title": "老铺黄金套保缺口仿真假设登记（本包 simulation_register 全部条目）",
         "publisher": "RiskCase 生成仿真数据任务", "retrieved_at": "2026-12-20",
         "wind_tool": None, "content_hash": None},
        {"reference_id": P_FRAME, "source_type": "PUBLIC_SOURCE",
         "title": "RiskCase 相似度方案字段说明（2026-11-22）：C4 应披露年数定义（2023 年以来）、C1/C2 红线",
         "publisher": "RiskCase 项目文档", "retrieved_at": "2026-12-20",
         "wind_tool": None,
         "content_hash": None},
    ],

    "contract_notes": [
        "profile 与 simulation_register/market_reference/sources 为项目扩展字段（Request.md 实例与"
        "基座修订提案 B、数据归一包实践允许）；基础结构遵循 03_外部报回/基座端报回资料/"
        "agent-bundles.v1.schema.json（M1 修订稿）。",
        "仿真字段的 field_status 取枚举内最接近的 USER_PROVIDED_UNCORROBORATED（数值在包内自洽但未经"
        "独立公开证实），并以 provenance.source_type=DEMO_ASSUMPTION 显式标注仿真属性；"
        "该映射为本次演示的工程处理，建议基座在 schema 下一版增加 DEMO_ASSUMPTION 字段状态。",
        "direction 语义校验：profile.direction=INPUT_COST 对应 RP-AU-INPUT-001（采购端主路径）；"
        "RP-AU-INV-001 为存货/售价端路径（OUTPUT_REVENUE），两路径并存由本包 scenario_candidates 分别挂接。",
    ],
}

bundle_path = os.path.join(OUT, "CaseAnalysisBundle_CASE-AU-DEMO-001.json")
with open(bundle_path, "w", encoding="utf-8") as f:
    json.dump(bundle, f, ensure_ascii=False, indent=1)

# ---------- 8. 校验 ----------
import jsonschema

schema = json.load(open(os.path.join(BASE, "..", "03_外部报回", "基座端报回资料",
                                      "agent-bundles.v1.schema.json"), encoding="utf-8"))
jsonschema.validate(bundle, schema)
print("schema validation: PASS")

# 机械自检
assert bundle["input_hash"] and len(bundle["input_hash"]) == 64
assert bundle["outcome"] == "SUCCESS" and bundle["data_gaps"]
assert bundle["identity_status"] == "CONFIRMED"
for rp in bundle["risk_paths"]:
    assert rp["direction_code"] in ("INPUT_COST", "OUTPUT_REVENUE")
    for step in ("business_link", "exposure_direction", "transmission", "business_impact"):
        s = rp[step]
        assert s["support_type"] in ("DIRECT_SOURCE", "USER_PROVIDED", "CONDITIONAL_INFERENCE", "UNKNOWN")
        if s["support_type"] in ("DIRECT_SOURCE", "USER_PROVIDED"):
            assert s["reference_ids"], rp["risk_path_id"] + "." + step
        if s["support_type"] == "CONDITIONAL_INFERENCE":
            assert s["inference_conditions"] and s["unknown_conditions"]
        assert "allowed_wording" in s
sim_fields = {r["field"] for r in bundle["simulation_register"]}
for k in ("commodity_cost_ratio", "procurement_mode", "notional_end_100m",
          "notional_purchased_100m", "futures_ratio", "hedge_years_disclosed"):
    assert bundle["profile"][k]["provenance"]["source_type"] == "DEMO_ASSUMPTION", k
assert c1 > 0.01 and c1 < 1.5 and c2 > 0.02 and c2 < 3.0
ref_stat = [r["reference_status"] for r in bundle["case_records"]]
assert ref_stat.count("REFERENCEABLE") == 2 and ref_stat.count("NOT_REFERENCEABLE") == 1
print("self checks: PASS")
print("C1 =", c1, "C2 =", c2, "C4 =", c4)
print("gold_cost =", gold_cost, "亿 | inv gold-equiv =", round(inv_grams / 1e6, 2),
      "吨 | annual buy =", round(buy_grams / 1e6, 2), "吨 | pilot =", pilot_lots, "手")
print("E1 =", round(e1_spot, 4), "E2 =", round(e2, 4), "E3 =", round(basis_now, 6))
print("bundle ->", bundle_path)
print("market csv ->", csv_path)
print("input hash =", INPUT_HASH)

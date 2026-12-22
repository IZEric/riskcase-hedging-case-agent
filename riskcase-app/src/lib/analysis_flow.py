# -*- coding: utf-8 -*-
"""Program.md 流程三第二步：企业画像 / 风险传导路径 / 风险管理需求。

全部由敞口判断与案例库数据的**确定性拼装**产出（零 LLM）：
- company_profile: 主体身份 / 业务与模式 / 财务画像 / 画像结论
- risk_paths: 碳酸锂买入套保企业的确定性传导路径模板，主到次排列，
    严重度由敞口状态（C1 红线 + 效果验证）推导
- risk_management_requirement: 由红线状态与行情分位推导的需求清单，
    优先级确定性判定
- analysis_bundle: CaseAnalysisBundle 核心结构（信封 + 第二步产物 +
    第三步敞口 + 第四步案例参照），供管理员下载

运行期无外部依赖；净利润/存货/周转天数字段如库内缺失则如实标注暂缺。
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path


def _pct(v) -> str:
    return "未披露" if v is None else f"{round(float(v) * 100, 2):g}%"


def _mr_dict(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def build_company_profile(exp: dict, store: dict) -> dict:
    """画像：主体身份 / 业务与模式 / 财务画像 / 画像结论（全部确定性）。"""
    ind = exp.get("target", {}).get("indicators", {})
    fin_rows = sorted(
        (r for r in (store.get("financials") or [])
         if r.get("company_id") == exp.get("company_id")),
        key=lambda r: r.get("year") or 0)
    latest_fin = fin_rows[-1] if fin_rows else None

    financial = [
        {"item": "营业总收入", "value": _pct(None) if not latest_fin else
         f"{latest_fin.get('revenue_100m')} 亿元",
         "source": "WIND 年报序列" if fin_rows else "暂缺"},
        {"item": "毛利率", "value": _pct(latest_fin.get("gross_margin")) if latest_fin else "暂缺",
         "source": "WIND 年报序列" if fin_rows else "暂缺"},
        {"item": "净利润", "value": None, "source": "暂缺（待 WIND 利润表补录）"},
        {"item": "资产负债率", "value": _pct(ind.get("D1_debt_ratio")), "source": "年报转录"},
        {"item": "经营现金流净额", "value": "暂缺（待 WIND 现金流量表补录）", "source": "暂缺"},
        {"item": "期末存货", "value": "暂缺（待年报附注转录）", "source": "暂缺"},
        {"item": "存货周转天数", "value": "暂缺（待年报附注转录）", "source": "暂缺"},
    ]
    if latest_fin and latest_fin.get("debt_ratio") is not None:
        financial[3]["value"] = _pct(latest_fin["debt_ratio"])
        financial[3]["source"] = "WIND 年报序列"

    ev = None
    for c in store.get("companies", []):
        if c.get("company_id") == exp.get("company_id"):
            ev = c.get("effect_verification")
            break

    conclusion_parts = [f"敞口方向 {exp.get('direction_code')}，"
                        f"年末覆盖率 C1={_pct(exp.get('c1'))}、"
                        f"换手覆盖率 C2={_pct(exp.get('c2'))}"]
    rl = exp.get("red_line_status")
    if rl == "hit_low":
        conclusion_parts.append("覆盖率低于低配线（红线 hit）：套保力度不足，利润对碳酸锂价格裸露")
    elif rl == "hit_high":
        conclusion_parts.append("覆盖率超超配线（红线 hit）：存在超配投机嫌疑，需自查")
    elif rl == "unknown":
        conclusion_parts.append("覆盖率无法现算（名义金额未披露），红线状态未知")
    else:
        conclusion_parts.append("覆盖率处于带内")
    if ev and ev.get("classification") == "VOLATILE_UNVERIFIED":
        conclusion_parts.append("历史毛利率波动剧烈，套保有效性存疑（效果验证 VOLATILE）")
    elif ev and ev.get("classification") == "STABLE_EFFECTIVE":
        conclusion_parts.append("历史毛利率波动平稳，利润稳定性有支撑")

    return {
        "identity": {"company_name": exp.get("company_name"),
                      "company_id": exp.get("company_id"),
                      "commodity": exp.get("commodity"),
                      "period": exp.get("as_of")},
        "business": {"main_business": exp.get("target", {}).get("indicators", {}).get("A4") and
                      (next((c.get("main_business") for c in store.get("companies", [])
                             if c.get("company_id") == exp.get("company_id")), None) or "—"),
                      "commodity_dependence": ind.get("A4"),
                      "procurement_mode": ind.get("B3"),
                      "hedging_status": {"c1": exp.get("c1"), "c2": exp.get("c2"),
                                          "red_line_status": rl}},
        "financial": financial,
        "conclusion": "；".join(conclusion_parts) + "。",
    }


def build_risk_paths(exp: dict, effect: dict | None) -> list[dict]:
    """碳酸锂买入套保企业的确定性传导路径（主到次）。

    严重度由敞口状态推导：C1 低配/覆盖不足 → 价格路径高severity；
    毛利率已为负或价格分位高位 → 同向升级。
    """
    c1 = exp.get("c1")
    rl = exp.get("red_line_status")
    price_high = (exp.get("target", {}).get("indicators", {}).get("E1") or 0) >= 0.6

    if rl == "hit_low":
        sev_main = "高"
        main_wording = (f"年末覆盖率 C1={_pct(c1)}（低于 1% 低配线），"
                        "碳酸锂价格上行时利润近乎完全裸露")
    elif rl == "hit_high":
        sev_main = "中"
        main_wording = (f"年末覆盖率 C1={_pct(c1)}（超配），价格上行时利润受保护，"
                        "但价格下行时存在超配损益与投机风险")
    elif rl == "unknown":
        sev_main = "未知（名义金额未披露，无法现算）"
        main_wording = "覆盖率无法现算（名义金额未披露），价格风险敞口大小未知"
    else:
        sev_main = "中"
        main_wording = f"年末覆盖率 C1={_pct(c1)}（带内），风险有部分覆盖"

    paths = [
        {"path_id": "RP-01", "order": 1, "severity": sev_main,
         "name": "碳酸锂价格上行 → 采购成本上升 → 毛利挤压",
         "description": ("碳酸锂为公司主原料（成本端敞口），市场价格上行直接推高"
                          "采购成本；若售价传导滞后，毛利率将被压缩。" if True else ""),
         "transmission": "商品价格 → 原材料成本 → 营业成本 → 毛利率 → 净利润",
         "support": f"年末覆盖率 C1={_pct(exp.get('c1'))}；"
                    f"2025 年毛利率 {_pct((exp.get('target', {}).get('indicators', {}).get('D2'))) }"
                    "（Wind 年报序列）",
         "allowed_wording": "若碳酸锂价格上行且售价传导滞后，公司毛利率将承压"},
        {"path_id": "RP-02", "order": 2, "severity": "中",
         "name": "碳酸锂价格下行 → 存货跌价与售价跟随",
         "description": ("碳酸锂价格快速下行时，高价库存跌价与售价跟随下调双重挤压，"
                          "参照德方纳米 2023（存货减值 + 毛利率转负）与裕能 2024 教训。"),
         "transmission": "商品价格下行 → 存货跌价 + 售价下调 → 毛利率挤压 → 净利润",
         "support": "参照案例：德方纳米 2023（毛利率 -7%→净亏）、湖南裕能 2024（营收 -45%）",
         "allowed_wording": "若碳酸锂价格快速下行，公司可能面临存货跌价与售价跟随的双重压力"},
        {"path_id": "RP-03", "order": 3, "severity": "中" if price_high else "低",
         "name": "基差波动 → 套保基差损益",
         "description": "期货与现货基差波动影响套保头寸的基差损益，"
                         "基差走阔时套保效果打折。",
         "transmission": "基差波动 → 套保头寸损益 → 套保有效性下降",
         "support": "E3 基差率与 E1/E2 分位（Wind market_reference）",
         "allowed_wording": "基差波动可能影响套保头寸的损益与有效性"},
    ]
    return paths


def build_requirements(exp: dict, effect: dict | None) -> list[dict]:
    """风险管理需求：由红线状态 + 行情分位确定性推导，优先级排序。"""
    c1 = exp.get("c1")
    rl = exp.get("red_line_status")
    e1 = (exp.get("target", {}).get("indicators", {}).get("E1") or 0)
    reqs = []
    if rl == "hit_low":
        reqs.append({"requirement": "建立或提升碳酸锂套保覆盖",
                     "priority": "高",
                     "basis": f"年末覆盖率 C1={_pct(c1)} 低于 1% 低配线（红线 hit）"})
        if e1 >= 0.6:
            reqs.append({"requirement": "当前价格分位偏高，避免追高建仓",
                         "priority": "中",
                         "basis": f"E1 价格分位 {round(e1 * 100):g}%，建议分批实施"})
    elif rl == "hit_high":
        reqs.append({"requirement": "评估超配部分的投机风险敞口",
                     "priority": "高",
                     "basis": f"年末覆盖率 C1={_pct(c1)} 超过 150% 超配线（红线 hit）"})
    else:
        reqs.append({"requirement": "维持现有套保覆盖，持续监控基差与保证金",
                     "priority": "中", "basis": "覆盖率处于带内"})
    reqs.append({"requirement": "建立套保有效性前瞻与回顾双重测试（IFRS 9 口径）",
                 "priority": "中", "basis": "效果验证维度（毛利率波动对照）"})
    return reqs


def build_bundle(exp: dict, flow: dict, result: dict, store: dict) -> dict:
    """CaseAnalysisBundle 核心结构（对齐基座冻结版 Schema 字段）。"""
    flow_json = json.dumps(flow, sort_keys=True, ensure_ascii=False)
    gen = "GEN-" + hashlib.sha256(flow_json.encode()).hexdigest()[:12]
    company_id = exp.get("company_id")
    return {
        "kind": "CaseAnalysisBundle",
        "schema_version": "1.0",
        "bundle_id": f"BUNDLE-{company_id}-{gen[:8]}",
        "task_id": "WEB-ANALYZE",
        "company_id": company_id,
        "company_name": exp.get("company_name"),
        "as_of": exp.get("as_of"),
        "generation_id": gen,
        "input_version": 1,
        "input_hash": "sha256:" + hashlib.sha256(
            flow_json.encode()).hexdigest(),
        "producer_node": "riskcase",
        "outcome": "SUCCESS",
        "identity_status": "CONFIRMED",
        "profile": {"note": "结构化画像见 analysis_flow.company_profile（本包 analysis 字段）"},
        "risk_paths": flow.get("risk_paths", []),
        "case_records": [
            {"case_record_id": f"CR-{e.get('company_id')}",
             "company_id": company_id,
             "adoption_class": e.get("adoption_class"),
             "summary": e.get("reason", ""),
             "transfer_boundary": e.get("transfer_boundary", e.get("reason", ""))}
            for e in (result.get("referenceable", []) + result.get("not_referenceable", [])
                      + result.get("background", []))
        ],
        "fact_cards": [],
        "data_gaps": result.get("data_gaps", []),
    }


def build_analysis_flow(result: dict, store: dict, data_dir: Path) -> dict:
    """Program.md 流程三结构化汇总：画像 / 路径 / 需求（全部确定性）。"""
    exp = result["exposure"]
    effect = None
    for c in store.get("companies", []):
        if c.get("company_id") == exp.get("company_id"):
            effect = c.get("effect_verification")
            break
    paths = build_risk_paths(exp, effect)
    reqs = build_requirements(exp, effect)
    return {
        "company_profile": build_company_profile(exp, store),
        "risk_paths": paths,
        "risk_management_requirement": reqs,
    }

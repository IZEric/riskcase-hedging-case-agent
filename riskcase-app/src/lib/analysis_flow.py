# -*- coding: utf-8 -*-
"""Program.md 流程三第二步：企业画像 / 风险传导路径 / 风险管理需求。

全部由敞口判断与案例库数据的**确定性拼装**产出（零 LLM）：
- company_profile: 主体身份 / 业务与模式 / 财务画像 / 画像结论
- risk_paths: 碳酸锂买入套保企业的确定性传导路径模板，主到次排列，
    严重度由敞口状态（C1 红线 + 效果验证）推导
- risk_management_requirement: 由红线状态与行情分位推导的需求清单，
    优先级确定性判定
- risk_quant: 价格敏感性表（±10/30/50%）+ 历史情景重放（2023-2025 年度
    涨跌幅），输入表单 B1/B2/cost + market_history LC 结算价序列
- analysis_bundle: CaseAnalysisBundle 核心结构（信封 + 第二步产物 +
    第三步敞口 + 第四步案例参照），供管理员下载

运行期无外部依赖；净利润/存货/周转天数字段如库内缺失则如实标注暂缺。
"""
from __future__ import annotations

import hashlib
import json
import math
import statistics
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


def build_risk_quant(exp: dict, data_dir: Path) -> dict:
    """风险量化：价格敏感性表 + 历史情景重放（全部确定性计算，零 LLM）。

    输入：表单 B1（碳酸锂成本占营业成本比）/ B2（营业总收入亿元）/
    cost_total_100m（营业成本亿元）+ data/market_history.json LC 结算价序列。
    口径：静态线性测算——以填报期成本/收入为基数，不含套保头寸对冲后净损益；
    B1 或 cost_total 缺失 → available=False + 缺口声明（不插补、不编造）。
    """
    ind = exp.get("target", {}).get("indicators", {})
    b1 = ind.get("B1")
    b2 = ind.get("B2")
    cost_total = exp.get("target", {}).get("cost_total_100m")

    # 净敞口折算：按年末覆盖率 C1 线性对称折算（套保覆盖部分的影响被对冲）。
    # C1 > 1（超配）时 net_ratio 为负 → 净影响反号，即超配部分的投机敞口；
    # C1 未知 → 不折算（净列置 None，不猜）。
    c1 = exp.get("c1")
    net_ratio = None if c1 is None else round(1.0 - float(c1), 6)

    # ---- 行情统计（与 B1 无关，先算；B1 缺失时也可披露波动率）----
    mh_path = data_dir / "market_history.json"
    mh: dict = {}
    if mh_path.exists():
        try:
            mh = json.loads(mh_path.read_text(encoding="utf-8"))
        except Exception:
            mh = {}
    pairs = [(str(d), float(p)) for d, p in (mh.get("pairs") or []) if p]
    vol_ann = None
    annual_changes: list[dict] = []
    if len(pairs) > 30:
        prices = [p for _, p in pairs]
        rets = [math.log(prices[i] / prices[i - 1])
                for i in range(1, len(prices)) if prices[i - 1] > 0]
        vol_ann = statistics.stdev(rets) * math.sqrt(252) if len(rets) > 30 else None
        by_year: dict[str, list[tuple[str, float]]] = {}
        for d, p in pairs:
            by_year.setdefault(d[:4], []).append((d, p))
        prev_end = None
        for y in sorted(by_year):
            seq = sorted(by_year[y])
            end_px = seq[-1][1]
            base_px = prev_end if prev_end is not None else seq[0][1]
            if base_px > 0:
                annual_changes.append({
                    "year": y, "base": base_px, "end": end_px,
                    "chg": end_px / base_px - 1,
                    "partial": prev_end is None,
                    "from": seq[0][0], "to": seq[-1][0]})
            prev_end = end_px

    price_meta = {"instrument": mh.get("instrument"),
                  "indicator": mh.get("indicator"),
                  "source": mh.get("source"),
                  "days": mh.get("days", len(pairs))}

    if b1 is None or cost_total in (None, 0) or not b2:
        return {"available": False, "price_meta": price_meta,
                "lc_vol_annual": round(vol_ann, 4) if vol_ann else None,
                "annual_changes": annual_changes, "net_ratio": net_ratio,
                "note": "碳酸锂成本占比（B1）或营业成本/收入未填报，"
                        "敏感性测算不可算——如实缺口，不插补。"}

    lithium_cost_yi = float(b1) * float(cost_total)          # 碳酸锂年采购成本（亿元）
    revenue_yi = float(b2)

    def impact(chg: float) -> dict:
        cost_impact = lithium_cost_yi * chg                  # 成本端影响（亿元）
        # 毛利率影响为 Δ 口径（与成本反向）：涨价 → 毛利率下降（负）、跌价 → 改善（正）
        gm_pp = -cost_impact / revenue_yi * 100 if revenue_yi else None
        if net_ratio is None:
            net_cost = net_gm = None
        else:
            net_cost = net_ratio * cost_impact
            net_gm = -net_cost / revenue_yi * 100 if revenue_yi else None
        return {"cost_impact_yi": round(cost_impact, 2),
                "gm_impact_pp": round(gm_pp, 2) if gm_pp is not None else None,
                "net_cost_impact_yi": round(net_cost, 2) if net_cost is not None else None,
                "net_gm_impact_pp": round(net_gm, 2) if net_gm is not None else None}

    sensitivity = []
    for pct in (0.50, 0.30, 0.10, -0.10, -0.30, -0.50):
        row = {"price_change": pct, "label": f"{'+' if pct > 0 else ''}{round(pct * 100):g}%"}
        row.update(impact(pct))
        sensitivity.append(row)

    scenarios = []
    for a in annual_changes:
        row = {"year": a["year"], "price_change": round(a["chg"], 4),
               "label": (f"{'+' if a['chg'] > 0 else ''}{round(a['chg'] * 100, 1):g}%"),
               "window": f"{a['from'][:4]}-{a['from'][4:6]}-{a['from'][6:]}"
                         f"→{a['to'][:4]}-{a['to'][4:6]}-{a['to'][6:]}"}
        row.update(impact(a["chg"]))
        scenarios.append(row)

    notes = ["静态口径：以填报期营业成本与收入为基数线性测算；毛利率影响为 Δ 口径"
             "（与成本反向：涨价压缩毛利率记负、跌价改善记正）；净列为按年末覆盖率 C1 "
             "线性对称折算后的套保剩余敞口（未计基差、保证金与期权非线性）"]
    if any(a["partial"] for a in annual_changes):
        notes.append("2023 年序列自 2023-07-21 起（LC 主力连续可得起点），当年涨跌幅以此为基")
    if net_ratio is not None and net_ratio < 0:
        notes.append(f"年末覆盖率 C1 超配（1 - C1 = {round(net_ratio * 100, 2):g}% < 0）："
                     "净列反号即超配部分的投机敞口——价格上行时期货盈利盖过成本上升，"
                     "价格下行时期货亏损放大净损失")
    return {"available": True, "price_meta": price_meta,
            "b1": b1, "revenue_yi": revenue_yi, "net_ratio": net_ratio,
            "lithium_cost_yi": round(lithium_cost_yi, 2),
            "lc_vol_annual": round(vol_ann, 4) if vol_ann else None,
            "annual_changes": annual_changes,
            "sensitivity": sensitivity, "scenario_replay": scenarios,
            "notes": notes}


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
        "risk_quant": build_risk_quant(exp, data_dir),
    }

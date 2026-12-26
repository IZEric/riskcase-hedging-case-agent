# -*- coding: utf-8 -*-
"""套保策略画像层（v14 D，老师问题 4）：从库内数据确定性推断每家企业的
套保策略结构，回答"好同学/坏同学好在哪里、坏在哪里、向谁学什么"。

全部输入来自已库数据（c_governance 治理专表 / deriv_notes 金标准 /
effect_verification 效果验证），零 LLM；推断规则确定性、可审计。

策略类型标签（规则判定）：
- 制度化稳健型：制度齐备 + 连续披露 + 效果验证平稳——好同学
- 稳健覆盖型：覆盖率带内 + 无明显瑕疵——好同学
- 高配投机型：金标准覆盖率超超配线——坏同学（投机敞口）
- 零建仓型：真实披露零持仓/零保证金——最差（完全裸露）
- 纸面承诺型：授权承诺高 + 无实际持仓证据 + 财务结果剧烈波动——坏同学
- 低配裸露型：金标准覆盖率低于低配线——坏同学
- 待观察型：数据不足（新入库等）——不下结论

学习建议（负责人要求）：必须说清"学习怎样的结构"——输出该企业结构化
要素的具体值（授权比率 / 连续年数 / 工具组合 / 效果得分）+ 与用户企业
对应值的差异点 + 可操作做法清单（只从公告披露过的事实提炼，注明出处）。
"""
from __future__ import annotations

TARGET_CN_FIELDS = {
    "B1": "碳酸锂成本占比", "B2": "营业总收入", "B3": "采购模式",
    "CG1": "套保制度披露", "CG2": "套保授权承诺强度", "CG3": "连续披露年数得分",
    "CG4": "套保工具组合", "C1": "年末覆盖率（金标准）", "C2": "年内动用覆盖率（金标准）",
}


def _pct(v, digits: int = 1) -> str:
    return "—" if v is None else f"{round(float(v) * 100, digits):g}%"


def _pct_num(v) -> float | None:
    return None if v is None else round(float(v) * 100, 1)


def infer_strategy(case_id: str, company: dict, store: dict) -> dict:
    """单企业策略画像（确定性推断）。"""
    cg = (store.get("c_governance") or {}).get("companies") or {}
    rec = cg.get(case_id) or {}
    cg1 = (rec.get("cg1_system") or {}).get("level")
    cg2 = (rec.get("cg2_commitment") or {}).get("ratio")
    cg3_n = (rec.get("cg3_continuity") or {}).get("n_years") or 0
    cg3 = (rec.get("cg3_continuity") or {}).get("score")
    cg4_items = (rec.get("cg4_instruments") or {}).get("instruments") or []
    cg5 = (rec.get("cg5_result") or {}).get("score")
    ev = (company.get("effect_verification") or {}).get("classification")

    # 金标准覆盖率（deriv_notes 真实行）
    c1_real = None
    zero_real = False
    margin_balance = (company.get("actual_margin_balance") or {}).get("series") or []
    for r in (store.get("deriv_notes") or []):
        if r.get("company_id") != case_id:
            continue
        if r.get("source_type") == "DEMO_ASSUMPTION":
            continue
        c1 = r.get("notional_end_100m")
        if c1 == 0 or r.get("zero_disclosed"):
            zero_real = True
        if r.get("notional_end_100m") is not None:
            c1_real = r.get("notional_end_100m")

    structure = {
        "system_disclosure": ({0.0: "未披露制度", 0.5: "有公告未提及制度", 1.0: "制度齐备"}.get(
            cg1, "未披露制度") if cg1 is not None else "未披露制度"),
        "authorized_ratio_pct": _pct_num(cg2),
        "consecutive_years": cg3_n,
        "instruments": cg4_items,
        "effect_score_pct": _pct_num(cg5),
        "effect_classification": ev,
        "real_position_evidence": (bool(margin_balance) or c1_real is not None or zero_real),
    }

    practices = []
    if "期权" in cg4_items:
        practices.append("在期货基础上引入期权管理价格非线性风险（公告披露工具组合含期权）")
    if "掉期" in cg4_items or "远期" in cg4_items:
        practices.append("配合掉期/远期工具覆盖现货节奏（公告披露工具组合）")
    if cg3_n >= 3:
        practices.append(f"连续 {cg3_n} 年逐年披露套保方案——制度化执行而非临时操作"
                         "（公告逐年统计）")
    if cg1 == 1.0:
        practices.append("设有正式套保管理制度并经审议（公告披露制度文件）")
    if margin_balance:
        latest_mb = margin_balance[-1]
        practices.append(f"定期披露实际保证金投入（期末余额 {latest_mb.get('margin_balance_yi')} 亿，"
                         f"截至 {latest_mb.get('as_of')}）——承诺落实到持仓的证据")
    if c1_real is not None and not zero_real:
        practices.append("实际持仓名义金额披露完整（附注可查证）")

    # 标签判定（顺序敏感：先判极端坏 → 再判好 → 兜底待观察）
    # v14b：结果信号以毛利波动结果代理（cg5）为主——历史分类标签（含负毛利年
    # 触发的 VOLATILE）仅在其缺失时兜底；两信号冲突时结果优先（如国轩毛利
    # 波动 0.9pp 板块最稳但因 2021 微负毛利被归 VOLATILE）
    ev_bad = (cg5 <= 0.2) if cg5 is not None else (ev == "VOLATILE_UNVERIFIED")
    label, why = None, None
    if zero_real:
        label = "零建仓型"
        why = ("制度与公告齐备，但真实披露零持仓——从未建仓，价格波动完全裸露。"
               "坏在\"承诺与行动脱节\"：套保体系形同虚设。")
    elif c1_real is not None and c1_real > 1.5:
        label = "高配投机型"
        why = (f"年末覆盖率超过超配线（{_pct(c1_real)}）——超出实际经营需要的持仓"
               "构成投机敞口，价格反向波动时套保仓位放大亏损。")
    elif c1_real is not None and c1_real < 0.01 and ev_bad:
        label = "低配裸露型"
        why = (f"年末覆盖率仅 {_pct(c1_real)}，低于低配线，且毛利率波动剧烈——"
               "薄利 + 低覆盖 + 高波动三重叠加，价格风险直接穿透利润。")
    elif label is None and (cg2 is not None and cg5 is not None and cg5 <= 0.2
                            and ev_bad and not structure["real_position_evidence"]):
        label = "纸面承诺型"
        why = (f"授权承诺强度 {_pct(cg2)}（不低于板块中位），但无实际持仓披露证据，"
               f"且毛利率剧烈波动（结果代理仅 {_pct_num(cg5)} 分）——授权慷慨而执行缺位，"
               "疑似纸面套保。坏在\"说到没做到\"。")
    elif label is None and cg1 == 1.0 and cg3_n >= 3 and not ev_bad:
        label = "制度化稳健型"
        why = (f"制度齐备 + 连续 {cg3_n} 年披露 + 毛利率波动平稳"
               f"（结果代理 {_pct_num(cg5)} 分）——覆盖结构制度化执行，"
               "价格波动被有效熨平。好在\"说到做到\"。")
    elif label is None and not ev_bad and ev is not None:
        label = "稳健覆盖型"
        why = "毛利率波动平稳，未发现明显缺陷——覆盖结构与其经营匹配。"
    else:
        label = "待观察型"
        why = "披露数据不足，暂不给策略定性（新入库企业待转录补齐后再评）。"

    return {"company_id": case_id,
            "company_name": company.get("company_name"),
            "strategy_label": label,
            "why": why,
            "structure": structure,
            "practices": practices,
            "good_or_bad": ("好同学" if label in ("制度化稳健型", "稳健覆盖型")
                             else "坏同学" if label in ("高配投机型", "零建仓型",
                                                        "纸面承诺型", "低配裸露型")
                             else "待观察")}


def _target_structure(exp: dict, store: dict, form_summary: dict | None) -> dict:
    """用户企业（目标）的结构要素（表单自报 + 注入值）。"""
    ind = (exp.get("target") or {}).get("indicators") or {}
    return {
        "authorized_ratio_pct": _pct_num(ind.get("CG2")),
        "consecutive_years": (ind.get("C4_years_disclosed") or 0),
        "instruments_count": round((ind.get("CG4") or 0) * 4) if ind.get("CG4") is not None else None,
        "coverage_pct": _pct_num(exp.get("c1")),
        "started": exp.get("hedging_started", "已开展"),
    }


def build_learning_advice(exp: dict, result: dict, store: dict) -> dict:
    """策略学习建议（老师问题 4 的最终出口）：向谁学、学怎样的结构、差在哪。"""
    scenario = (exp.get("scenario") or {}).get("business_scenario") or "normal"
    target = _target_structure(exp, store, exp.get("form_summary"))
    profiles = {}
    for c in (store.get("companies") or []):
        cid = c.get("company_id")
        if cid:
            profiles[cid] = infer_strategy(cid, c, store)

    good_pool = [e for e in (result.get("referenceable") or [])
                 if profiles.get(e.get("company_id"), {}).get("good_or_bad") == "好同学"]
    good_pool.sort(key=lambda e: e.get("total_score") or 0, reverse=True)
    benchmark = good_pool[0] if good_pool else None

    bad_pool = [e for e in (result.get("not_referenceable") or [])
                if profiles.get(e.get("company_id"), {}).get("good_or_bad") == "坏同学"]

    lines: list[dict] = []
    if benchmark:
        bp = profiles[benchmark["company_id"]]
        st = bp["structure"]
        diffs = []
        if target.get("authorized_ratio_pct") is not None and st.get("authorized_ratio_pct") is not None:
            diffs.append(f"授权承诺强度：您 {target['authorized_ratio_pct']:g}% vs 它 {st['authorized_ratio_pct']:g}%"
                         + ("（您偏低——可评估提升授权规模）" if target["authorized_ratio_pct"] < st["authorized_ratio_pct"]
                            else "（您不低——关键在执行落实）"))
        if st.get("consecutive_years"):
            diffs.append(f"制度化程度：它连续 {st['consecutive_years']} 年逐年披露套保方案，"
                         f"您披露年数 {target.get('consecutive_years') or 0} 年——"
                         + ("逐年滚动披露是制度化执行的标志" if (target.get("consecutive_years") or 0) < st["consecutive_years"] else ""))
        if st.get("instruments"):
            diffs.append(f"工具组合：它披露 {'、'.join(st['instruments'])}（{len(st['instruments'])} 种），"
                         f"您披露 {target.get('instruments_count') or 0} 种——"
                         + ("可研究多工具组合的风险分层作用" if (target.get("instruments_count") or 0) < len(st["instruments"]) else ""))
        lines.append({
            "role": "标杆结构（向它学什么）",
            "company": benchmark.get("company_name"),
            "label": bp["strategy_label"],
            "structure": st,
            "diffs": diffs,
            "practices": bp["practices"],
            "wording": (
                f"向{benchmark.get('company_name')}学习（{bp['strategy_label']}）："
                f"它的覆盖结构是——授权承诺强度 {st.get('authorized_ratio_pct'):g}%"
                f"（以年营业成本为基数的授权额度比例）、连续 {st.get('consecutive_years')} 年"
                f"逐年披露套保方案、工具组合 {'、'.join(st.get('instruments') or []) or '未披露'}、"
                f"毛利率波动结果代理 {st.get('effect_score_pct'):g} 分。"
                + (f"与您（{exp.get('company_name')}）的差异：" + "；".join(diffs) if diffs else "")
                + ("。可操作做法：" + "；".join(bp["practices"]) if bp["practices"] else "")),
        })
    for e in bad_pool[:2]:
        bp = profiles.get(e.get("company_id")) or {}
        lines.append({
            "role": "反面结构（避免什么）",
            "company": e.get("company_name"),
            "label": bp.get("strategy_label"),
            "why": bp.get("why"),
            "wording": f"避免{e.get('company_name')}的结构（{bp.get('strategy_label')}）：{bp.get('why')}",
        })
    return {"scenario": scenario,
            "target_structure": target,
            "advice": lines}
